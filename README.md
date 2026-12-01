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
Run the tests with `python manage.py test`.

## Branches
`main` (stable) <- `develop` (integration) <- `feature/feedback-submission`, `feature/feedback-browse`.
