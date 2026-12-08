# Quick Campus Feedback

Django 6.1 (templates) + PostgreSQL / Supabase. A web app where students submit categorized feedback about school facilities and services and browse what others have shared.

## Core feature (Project Development 2): Student Feedback
A full vertical slice: `Feedback` model (PostgreSQL), Django views/forms/URLs, and templates.

| Who | What they can do |
|---|---|
| Student | Submit feedback (title, category, description), see "My Feedback", edit and delete their own entries, browse all feedback, search by keyword, filter by category, sort by date |
| Administrator | Browse all feedback (with author names), open any entry, delete inappropriate entries, see totals and per-category counts on the admin dashboard |

Business rules: title at least 5 characters; description at least 10; a student cannot reuse one of their own titles; at most 5 new submissions per student per 24 hours. Other students see feedback as "Anonymous student"; only the author and administrators see usernames.

Pages: `/feedback/` (all), `/feedback/mine/`, `/feedback/new/`, `/feedback/<id>/`, `/feedback/<id>/edit/`, `/feedback/<id>/delete/`.

## Standard features (Project Development 1)
Registration (school email only, unique username/email, hashed passwords), login/logout, role dashboards (Student and Administrator), profile page.

## Setup
```bash
python -m venv .venv
.venv\Scripts\activate            # Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env            # Mac/Linux: cp .env.example .env  -> fill in your Supabase/PostgreSQL details
python manage.py migrate
python manage.py createsuperuser  # this account becomes the Administrator
python manage.py runserver
```
Set `DEBUG=True` in `.env` only for local development; it defaults to `False` (custom 404/500 pages are shown when it is off, and the Django admin site loses its CSS unless you use `runserver --insecure`).

## Running the tests
```bash
python manage.py test                  # all tests (accounts, feedback core feature, hardening)
python manage.py test feedback         # only the core feature
python manage.py test feedback.tests_hardening   # only the PD3 hardening tests
```
Django creates a temporary `test_<dbname>` database on the server in `.env` and removes it afterwards, so your real data is never touched. If your database user is not allowed to create databases, run the tests on a throwaway in-memory SQLite database instead:
```bash
set TEST_DB=sqlite && python manage.py test        # Windows cmd
$env:TEST_DB="sqlite"; python manage.py test        # PowerShell
TEST_DB=sqlite python manage.py test                # Mac/Linux
```

## Hardening (Project Development 3)
- **Access control:** every feedback view requires login; roles are checked inside the views (students create/edit, owners or admins delete); other users' records return 404.
- **Safe actions:** edit and delete only change data on POST (GET shows the form or the delete confirmation; PUT/PATCH/DELETE return 405); every form has a CSRF token.
- **Validation:** server-side rules in the form and the model, plus database constraints (unique title per student, allowed categories, no blank text).
- **Integrity:** the "5 per 24 hours" check and the insert run in one `transaction.atomic()` block with a row lock; redirect-after-POST; `select_related` on list/detail pages; `on_delete=CASCADE` for the author (feedback is removed with the account).
- **Errors:** custom `404.html`, `403.html`, `500.html` and CSRF-failure pages; no debug pages when `DEBUG=False`.
- **Secrets:** `SECRET_KEY`, database credentials and `DEBUG` come from `.env` (ignored by git).

## Branches
`main` (stable) <- `develop` (integration) <- work branches: `feature/feedback-submission`, `feature/feedback-browse` (PD2); `fix/...`, `hardening/...`, `test/...` (PD3).


## Deployment
**Live site:** https://quickcampusfeedback.onrender.com
Hosted on Render (free plan, may take about a minute to wake up) with a Supabase PostgreSQL database.

### Test accounts
| Role | Username | Password |
|---|---|---|
| Administrator | testadmin | Campus-Admin-2026 |
| Student | user2 | Campus-Test-2026 |

### Deployment steps
1. Create a Supabase project and copy the Session pooler connection details.
2. Push the code to GitHub (`develop` to `main`).
3. On Render, create a Web Service from the `main` branch.
4. Build command `./build.sh`; start command `gunicorn campusfeedback.wsgi:application`.
5. Set environment variables: `SECRET_KEY`, `DEBUG=False`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `DB_SSLMODE`, `ALLOWED_EMAIL_DOMAIN`.
6. Create the administrator with `python manage.py createsuperuser` against the same database.