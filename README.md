# HazeTech Automation

HazeTech's internal platform for finding clients, managing leads and preparing outreach.

**It never sends messages itself.** For WhatsApp it opens an official click-to-chat link with your
draft filled in; you press send, then tell the app. Nothing is ever shown as "delivered".

## What works now

Login, dashboard, lead management (search, filters, sorting, pages, CSV import and export,
duplicate detection), outreach drafts and records, follow-ups, analytics, settings, light and
dark mode.

**Not active:** WhatsApp Cloud API (the inbox is structure only) and AI. "Suggested message" is a
fill-in-the-blanks template, not AI. There is no automatic discovery of businesses and no scraping.

## Technology

| Part | Tools |
|---|---|
| Frontend | React, Vite, JavaScript, Tailwind CSS, React Router, TanStack Query, Recharts, Lucide |
| Backend | FastAPI, SQLAlchemy, Pydantic, Alembic, psycopg 3, Argon2, PyJWT |
| Database | PostgreSQL |
| Checks | pytest, Vitest, Testing Library, ESLint |

## First-time setup (Windows PowerShell)

Run these from the project folder. You need Python 3.12, Node 24 and PostgreSQL.

### 1. Database

Development uses PostgreSQL 18 **inside WSL Ubuntu**. Keep an Ubuntu window open while working
(`wsl -d Ubuntu`); if WSL stops, so does the database.

The app has its own restricted role, `hazetech_app`, which owns only `hazetech_db` and
`hazetech_test_db`. On a new machine, create them in a WSL window:

```bash
sudo -u postgres psql -p 5432
```
```sql
CREATE ROLE hazetech_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
\password hazetech_app
CREATE DATABASE hazetech_db OWNER hazetech_app;
CREATE DATABASE hazetech_test_db OWNER hazetech_app;
REVOKE ALL ON DATABASE hazetech_db, hazetech_test_db FROM PUBLIC;
```

Do not point the app at a role that other projects use.

What the restriction does not do: PostgreSQL lets any role *connect* to another database whose
default access was never removed. `hazetech_app` was given no rights there. Blocking the
connection itself would mean changing those databases or the server's `pg_hba.conf`.

`docker-compose.yml` offers a throwaway PostgreSQL on port **5434** for someone without WSL.
It is not the development database for this project.

### 2. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

Edit `backend\.env`: put your database password in both database addresses and set `SECRET_KEY`
to the output of:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

If the password contains characters such as `@ : / # %`, URL-encode them.
Then create the tables and your login (the password is typed hidden):

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
```
```powershell
.\.venv\Scripts\python.exe -m app.cli create-admin
```

Forgot your password? Run `.\.venv\Scripts\python.exe -m app.cli reset-password`.

### 3. Frontend

```powershell
cd frontend
npm ci
Copy-Item .env.example .env
```

## Starting the app

Two terminals, both opened in the project folder.

Terminal 1, backend:

```powershell
cd backend; .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Terminal 2, frontend:

```powershell
cd frontend; npm run dev
```

| What | Address |
|---|---|
| App | http://localhost:5173 |
| API documentation | http://localhost:8000/docs |
| Health check | http://localhost:8000/health |

Open the app as `localhost`, not `127.0.0.1`, or the login cookie will not be sent.
To use `/docs` on protected routes, run `POST /api/v1/auth/login` there first.
Another project using port 8000 or 5173 must be stopped first.
Restart the backend after editing `.env`.

### Ubuntu / WSL equivalents

```bash
cd backend && python3 -m venv .venv-linux && . .venv-linux/bin/activate
pip install -r requirements-dev.txt
alembic upgrade head && python -m app.cli create-admin
uvicorn app.main:app --reload --port 8000
```
```bash
cd frontend && npm ci && npm run dev
```

Do not share `.venv` or `node_modules` between Windows and Linux.

## Tests

Backend tests need PostgreSQL. **They erase everything in the test database**, and refuse to run
unless its name ends in `_test_db`.

```powershell
cd backend; .\.venv\Scripts\python.exe -m pytest
```

Frontend, in this order:

```powershell
cd frontend; npm run lint
```
```powershell
cd frontend; npm test
```
```powershell
cd frontend; npm run build
```

## Project layout

```
backend/
  app/
    main.py        app setup, security headers, error messages
    config.py      settings from environment variables
    models.py      database tables
    schemas.py     input validation and response shapes
    security.py    passwords, session tokens, login limit
    routers/       API routes (thin)
    services/      the rules: leads, duplicates, CSV, outreach, follow-ups, statistics
    cli.py         create-admin, reset-password
  alembic/         database migrations
  tests/
frontend/src/
  pages/  components/  context/  lib/
deploy/            production Compose and HTTPS proxy
docs/DEPLOYMENT.md
```

## How it works, and why

- **Login:** the session is a signed token in an HttpOnly cookie, which page scripts cannot read.
  Signing out or changing the password cancels all earlier sessions. Passwords use Argon2.
  Five wrong attempts lock that email from your address for 15 minutes.
- **Forged requests:** changes are accepted only from the frontend's address (or `/docs`).
- **No sign-up:** accounts are created from the server's command line.
- **Duplicates:** numbers are compared in one format, so `0803…` equals `+234 803…`. A matching
  phone, WhatsApp number or email is blocked. A matching website, or name plus city, is a warning.
- **Delete means archive:** history is kept and the lead can be restored. "Erase" (from the Deleted
  view) removes everything, for data-erasure requests. Server backups keep old copies until they expire.
- **Follow-up dates** are stored only in follow-ups; a lead's "next follow-up" is read from them.
- **Last contacted** comes only from outreach you record. You can give a past date.
- **Analytics** use the first date each lead reached a stage. Moving a status backwards counts as
  correcting a mistake. Converting does not count as sending a proposal. Archived leads are excluded.
- **Time:** "today" and months follow Africa/Lagos.
- **CSV:** cells that a spreadsheet could run as a formula are exported with a leading `'`, which
  import removes again. Excel may drop the leading zero from phone numbers if you open and re-save
  a file; set that column to Text.
- **Secrets** exist only in backend environment files. Anything starting `VITE_` is public.

## Before connecting WhatsApp

- [ ] Meta business portfolio, business verification as required, and a WhatsApp Business account.
- [ ] Decide which phone number to register, after checking Meta's current rules on using one
      number in both the WhatsApp Business app and the Cloud API.
- [ ] Privacy policy, and a way to collect and prove opt-in. **Business-initiated messages require
      opt-in**; an approved template does not replace it, so cold outreach through the API is not allowed.
- [ ] Read Meta's current messaging policy, template rules, the customer service window and pricing.
- [ ] Deploy the backend with HTTPS (a webhook needs a public address).
- [ ] Build: webhook with signature checking and repeat-delivery handling, template sending,
      delivery statuses, incoming messages into the inbox, opt-out handling, and a background job
      for sending. Enforce opt-in and "Do not contact" on the server.
- [ ] Test with Meta's test number first; switch on only with your approval.

The database already has places for provider message IDs, delivery status and conversations.

For **AI** later: choose a provider, decide which lead details may be sent to it, set spending
limits, and keep a person approving every message.

## Other remaining work

Two-step login, database backups and a tested restore, error monitoring, bulk actions, and
a shared login-limit store if you ever run more than one backend process.
