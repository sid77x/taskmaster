import csv
import io
import os
from datetime import datetime, date

from flask import (Flask, render_template, request, redirect, url_for,
                   flash, make_response, abort)
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import (LoginManager, UserMixin, login_user, logout_user,
                         login_required, current_user)
from flask_mail import Mail, Message
from werkzeug.security import generate_password_hash, check_password_hash

# ---------------------------------------------------------------------------
# App configuration
# ---------------------------------------------------------------------------
app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///taskmaster.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Flask-Mail (stub – set env vars to enable real sending)
app.config['MAIL_SERVER'] = os.environ.get('MAIL_SERVER', 'smtp.gmail.com')
app.config['MAIL_PORT'] = int(os.environ.get('MAIL_PORT', 587))
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = os.environ.get('MAIL_USERNAME', '')
app.config['MAIL_PASSWORD'] = os.environ.get('MAIL_PASSWORD', '')
app.config['MAIL_DEFAULT_SENDER'] = os.environ.get('MAIL_DEFAULT_SENDER', 'noreply@taskmaster.app')

db = SQLAlchemy(app)
migrate = Migrate(app, db)
mail = Mail(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message_category = 'info'

# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class User(UserMixin, db.Model):
    """Application user – each user owns their own tasks."""
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    date_registered = db.Column(db.DateTime, default=datetime.utcnow)
    tasks = db.relationship('Todo', backref='owner', lazy=True,
                            cascade='all, delete-orphan')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f'<User {self.username}>'


PRIORITY_CHOICES = ['low', 'medium', 'high']
RECUR_CHOICES = ['none', 'daily', 'weekly', 'monthly']


class Todo(db.Model):
    """Task model with priority, deadline, and recurrence support."""
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.String(200), nullable=False)
    completed = db.Column(db.Boolean, default=False)
    date_created = db.Column(db.DateTime, default=datetime.utcnow)
    deadline = db.Column(db.Date, nullable=True)
    priority = db.Column(db.String(10), default='medium')   # low/medium/high
    recurrence = db.Column(db.String(10), default='none')   # none/daily/weekly/monthly
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

    def is_overdue(self):
        if self.deadline and not self.completed:
            return self.deadline < date.today()
        return False

    def __repr__(self):
        return f'<Task {self.id}>'


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

# ---------------------------------------------------------------------------
# Auth routes
# ---------------------------------------------------------------------------

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        confirm = request.form.get('confirm_password', '')

        if not username or not email or not password:
            flash('All fields are required.', 'danger')
            return render_template('register.html')
        if password != confirm:
            flash('Passwords do not match.', 'danger')
            return render_template('register.html')
        if User.query.filter_by(username=username).first():
            flash('Username already taken.', 'danger')
            return render_template('register.html')
        if User.query.filter_by(email=email).first():
            flash('Email already registered.', 'danger')
            return render_template('register.html')

        user = User(username=username, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        flash('Account created! Please log in.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user, remember=request.form.get('remember') == 'on')
            next_page = request.args.get('next')
            return redirect(next_page or url_for('index'))
        flash('Invalid username or password.', 'danger')
    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

# ---------------------------------------------------------------------------
# Task routes (protected)
# ---------------------------------------------------------------------------

@app.route('/', methods=['GET', 'POST'])
@login_required
def index():
    if request.method == 'POST':
        content = request.form.get('content', '').strip()
        priority = request.form.get('priority', 'medium')
        recurrence = request.form.get('recurrence', 'none')
        deadline_str = request.form.get('deadline', '')
        deadline = None
        if deadline_str:
            try:
                deadline = datetime.strptime(deadline_str, '%Y-%m-%d').date()
            except ValueError:
                flash('Invalid deadline date format.', 'danger')
                return redirect(url_for('index'))

        if not content:
            flash('Task content cannot be empty.', 'danger')
            return redirect(url_for('index'))

        if priority not in PRIORITY_CHOICES:
            priority = 'medium'
        if recurrence not in RECUR_CHOICES:
            recurrence = 'none'

        new_task = Todo(
            content=content,
            priority=priority,
            recurrence=recurrence,
            deadline=deadline,
            user_id=current_user.id
        )
        db.session.add(new_task)
        db.session.commit()
        flash('Task added!', 'success')
        return redirect(url_for('index'))

    # --- search & filter ---
    search_q = request.args.get('q', '').strip()
    filter_priority = request.args.get('priority', '')
    filter_status = request.args.get('status', '')
    filter_date_from = request.args.get('date_from', '')
    filter_date_to = request.args.get('date_to', '')

    tasks_query = Todo.query.filter_by(user_id=current_user.id)

    if search_q:
        tasks_query = tasks_query.filter(Todo.content.ilike(f'%{search_q}%'))
    if filter_priority in PRIORITY_CHOICES:
        tasks_query = tasks_query.filter_by(priority=filter_priority)
    if filter_status == 'done':
        tasks_query = tasks_query.filter_by(completed=True)
    elif filter_status == 'pending':
        tasks_query = tasks_query.filter_by(completed=False)
    if filter_date_from:
        try:
            df = datetime.strptime(filter_date_from, '%Y-%m-%d').date()
            tasks_query = tasks_query.filter(Todo.deadline >= df)
        except ValueError:
            pass
    if filter_date_to:
        try:
            dt = datetime.strptime(filter_date_to, '%Y-%m-%d').date()
            tasks_query = tasks_query.filter(Todo.deadline <= dt)
        except ValueError:
            pass

    tasks = tasks_query.order_by(Todo.date_created.desc()).all()
    return render_template('index.html', tasks=tasks, today=date.today())


@app.route('/toggle/<int:task_id>')
@login_required
def toggle(task_id):
    task = db.session.get(Todo, task_id)
    if task is None or task.user_id != current_user.id:
        abort(404)
    task.completed = not task.completed
    db.session.commit()
    return redirect(url_for('index'))


@app.route('/delete/<int:task_id>')
@login_required
def delete(task_id):
    task = db.session.get(Todo, task_id)
    if task is None or task.user_id != current_user.id:
        abort(404)
    db.session.delete(task)
    db.session.commit()
    flash('Task deleted.', 'info')
    return redirect(url_for('index'))


@app.route('/update/<int:task_id>', methods=['GET', 'POST'])
@login_required
def update(task_id):
    task = db.session.get(Todo, task_id)
    if task is None or task.user_id != current_user.id:
        abort(404)

    if request.method == 'POST':
        content = request.form.get('content', '').strip()
        priority = request.form.get('priority', 'medium')
        recurrence = request.form.get('recurrence', 'none')
        deadline_str = request.form.get('deadline', '')

        if not content:
            flash('Task content cannot be empty.', 'danger')
            return render_template('update.html', task=task,
                                   priorities=PRIORITY_CHOICES,
                                   recurrences=RECUR_CHOICES)

        task.content = content
        if priority in PRIORITY_CHOICES:
            task.priority = priority
        if recurrence in RECUR_CHOICES:
            task.recurrence = recurrence
        if deadline_str:
            try:
                task.deadline = datetime.strptime(deadline_str, '%Y-%m-%d').date()
            except ValueError:
                flash('Invalid deadline format.', 'danger')
                return render_template('update.html', task=task,
                                       priorities=PRIORITY_CHOICES,
                                       recurrences=RECUR_CHOICES)
        else:
            task.deadline = None

        db.session.commit()
        flash('Task updated!', 'success')
        return redirect(url_for('index'))

    return render_template('update.html', task=task,
                           priorities=PRIORITY_CHOICES,
                           recurrences=RECUR_CHOICES)

# ---------------------------------------------------------------------------
# Analytics route
# ---------------------------------------------------------------------------

@app.route('/analytics')
@login_required
def analytics():
    total = Todo.query.filter_by(user_id=current_user.id).count()
    done = Todo.query.filter_by(user_id=current_user.id, completed=True).count()
    pending = total - done
    overdue = sum(1 for t in Todo.query.filter_by(
        user_id=current_user.id, completed=False).all() if t.is_overdue())

    # Priority breakdown
    priority_counts = {}
    for p in PRIORITY_CHOICES:
        priority_counts[p] = Todo.query.filter_by(
            user_id=current_user.id, priority=p).count()

    # Recurrence breakdown
    recur_counts = {}
    for r in RECUR_CHOICES:
        recur_counts[r] = Todo.query.filter_by(
            user_id=current_user.id, recurrence=r).count()

    return render_template('analytics.html',
                           total=total, done=done, pending=pending,
                           overdue=overdue,
                           priority_counts=priority_counts,
                           recur_counts=recur_counts)

# ---------------------------------------------------------------------------
# Settings route
# ---------------------------------------------------------------------------

@app.route('/settings')
@login_required
def settings():
    return render_template('settings.html')

# ---------------------------------------------------------------------------
# CSV export / import
# ---------------------------------------------------------------------------

@app.route('/export/csv')
@login_required
def export_csv():
    tasks = Todo.query.filter_by(user_id=current_user.id).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['id', 'content', 'priority', 'deadline', 'recurrence',
                     'completed', 'date_created'])
    for t in tasks:
        writer.writerow([
            t.id, t.content, t.priority,
            t.deadline.isoformat() if t.deadline else '',
            t.recurrence, int(t.completed),
            t.date_created.strftime('%Y-%m-%d %H:%M:%S')
        ])
    resp = make_response(output.getvalue())
    resp.headers['Content-Disposition'] = 'attachment; filename=tasks.csv'
    resp.headers['Content-Type'] = 'text/csv'
    return resp


@app.route('/import/csv', methods=['POST'])
@login_required
def import_csv():
    file = request.files.get('csv_file')
    if not file or not file.filename.endswith('.csv'):
        flash('Please upload a valid CSV file.', 'danger')
        return redirect(url_for('settings'))

    stream = io.StringIO(file.stream.read().decode('utf-8'))
    reader = csv.DictReader(stream)
    imported = 0
    for row in reader:
        content = row.get('content', '').strip()
        if not content:
            continue
        priority = row.get('priority', 'medium')
        if priority not in PRIORITY_CHOICES:
            priority = 'medium'
        recurrence = row.get('recurrence', 'none')
        if recurrence not in RECUR_CHOICES:
            recurrence = 'none'
        deadline = None
        if row.get('deadline'):
            try:
                deadline = datetime.strptime(row['deadline'], '%Y-%m-%d').date()
            except ValueError:
                pass
        task = Todo(
            content=content, priority=priority,
            recurrence=recurrence, deadline=deadline,
            completed=bool(int(row.get('completed', 0))),
            user_id=current_user.id
        )
        db.session.add(task)
        imported += 1
    db.session.commit()
    flash(f'Imported {imported} task(s) successfully.', 'success')
    return redirect(url_for('settings'))

# ---------------------------------------------------------------------------
# Email reminder stub
# ---------------------------------------------------------------------------

@app.route('/send-reminders')
@login_required
def send_reminders():
    """Stub: send email reminders for overdue/due-today tasks."""
    tasks = [t for t in Todo.query.filter_by(
        user_id=current_user.id, completed=False).all()
             if t.deadline and t.deadline <= date.today()]
    if not tasks:
        flash('No tasks due today or overdue – nothing to remind.', 'info')
        return redirect(url_for('settings'))

    if app.config.get('MAIL_USERNAME'):
        try:
            body_lines = ['Your pending tasks that need attention:\n']
            for t in tasks:
                status = 'OVERDUE' if t.deadline < date.today() else 'DUE TODAY'
                body_lines.append(f'[{status}] {t.content} (deadline: {t.deadline})')
            msg = Message(
                subject='TaskMaster – Task Reminder',
                recipients=[current_user.email],
                body='\n'.join(body_lines)
            )
            mail.send(msg)
            flash(f'Reminder sent to {current_user.email}!', 'success')
        except Exception as exc:  # pylint: disable=broad-except
            flash(f'Could not send email: {exc}', 'danger')
    else:
        flash('Email reminders are not configured. Set MAIL_USERNAME / MAIL_PASSWORD env vars.', 'warning')
    return redirect(url_for('settings'))

# ---------------------------------------------------------------------------
# Google Calendar sync stub
# ---------------------------------------------------------------------------

@app.route('/sync/google-calendar')
@login_required
def sync_google_calendar():
    """Stub: Google Calendar OAuth2 integration – configure credentials to enable."""
    flash('Google Calendar sync is not yet configured. '
          'Set up OAuth2 credentials to enable this feature.', 'warning')
    return redirect(url_for('settings'))

# ---------------------------------------------------------------------------
# Application entry-point
# ---------------------------------------------------------------------------

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
