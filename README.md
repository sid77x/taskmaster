# TaskMaster

A feature-rich Flask task management application.

## Features

### Core Task Management
- **Add, edit, delete tasks** with a clean, responsive UI.
- **Mark tasks as complete / pending** with a single click.
- **Priority levels** – Low 🟢 / Medium 🟡 / High 🔴.
- **Deadlines** with overdue highlighting.
- **Recurring tasks** – Daily / Weekly / Monthly.
- **Search & filter** tasks by content, priority, status, and deadline date range.

### User Authentication (Flask-Login)
- **Register / login / logout** – every user manages their own tasks.
- Passwords stored as bcrypt hashes (via `werkzeug`).
- All task routes are login-protected.

### Analytics Dashboard
- Summary cards: total, completed, pending, and overdue tasks.
- **Pie chart** – completion status.
- **Bar chart** – tasks by priority.
- **Doughnut chart** – tasks by recurrence.
- **Progress bar** – completion rate percentage.
- Powered by [Chart.js](https://www.chartjs.org/).

### UI / UX
- **Bootstrap 5** responsive layout.
- **Navigation bar** with links to Tasks, Analytics, and Settings.
- **Dark mode toggle** (preference persisted in `localStorage`).
- Accessibility: `aria-label`, `role`, `aria-live`, semantic HTML.

### Data Integrations
- **CSV export** – download all your tasks as a CSV file.
- **CSV import** – bulk-import tasks from a CSV file.
- **Email reminders** *(stub)* – send yourself a reminder email for due/overdue tasks via Flask-Mail. Configure `MAIL_USERNAME` and `MAIL_PASSWORD` environment variables.
- **Google Calendar sync** *(stub)* – configure OAuth2 credentials to enable.

### Database Migrations
- Powered by **Flask-Migrate** (Alembic). Run `flask db upgrade` to apply migrations.

---

## Quick Start

```bash
# 1. Clone the repo
git clone https://github.com/sid77x/taskmaster.git
cd taskmaster

# 2. Create and activate a virtual environment
python -m venv env
source env/bin/activate        # Windows: env\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set environment variables (optional – sensible defaults provided for dev)
export SECRET_KEY="your-secret-key"
export MAIL_USERNAME="your@gmail.com"
export MAIL_PASSWORD="your-app-password"

# 5. Initialise / upgrade the database
flask db upgrade               # or: python app.py (runs db.create_all() on first run)

# 6. Run the app
python app.py
```

Then open http://127.0.0.1:5000 in your browser, register an account, and start managing tasks.

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `SECRET_KEY` | `dev-secret-key-change-in-production` | Flask session secret |
| `MAIL_SERVER` | `smtp.gmail.com` | SMTP server for email reminders |
| `MAIL_PORT` | `587` | SMTP port |
| `MAIL_USERNAME` | *(empty)* | Your email address |
| `MAIL_PASSWORD` | *(empty)* | Your email app password |
| `MAIL_DEFAULT_SENDER` | `noreply@taskmaster.app` | Sender address |

## CSV Import Format

Your CSV file should have the following columns (header row required):

```
content,priority,deadline,recurrence,completed
Buy groceries,low,2025-12-01,none,0
Weekly review,medium,,weekly,0
```

`deadline` should be `YYYY-MM-DD` or empty. `completed` should be `0` or `1`.

