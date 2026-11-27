# Deployment guide

**Nothing has been deployed.** These files are prepared but the production setup has not been run
on a server, and the Docker image has not yet been built.

```
app.hazetech.online  ->  Vercel (frontend)
api.hazetech.online  ->  Ubuntu server: Caddy (HTTPS) -> FastAPI -> cloud PostgreSQL
```

Both names are under `hazetech.online`, so the login cookie counts as same-site. A default
`*.vercel.app` preview address will **not** be able to sign in.

## Before you start

- **Use a separate server** from the giveaway app. Its k3s already uses ports 80 and 443.
- Approve **Caddy** as the HTTPS proxy (`deploy/Caddyfile`), or ask for another.
- Choose the cloud database now (it is deliberately not chosen during development). Set
  `DATABASE_URL` in `backend.env` to the provider's direct connection address with
  `?sslmode=require`, and use a PostgreSQL version close to development (18). Create a database
  user that owns only this database. No file changes are needed. To run PostgreSQL on the
  server instead, add `--profile selfhost-db` to every `docker compose` command below.

## 1. DNS

Create an `A` record `api` pointing to the server's fixed IP. Add `app.hazetech.online` in the
Vercel project, then create the record Vercel shows. Leave your existing website records alone.

## 2. Server (Ubuntu)

Install Docker Engine and the Compose plugin using Docker's official instructions. Allow inbound
ports 22 (from your address only), 80 and 443. Do not open 5432 or 8000.

Get the code onto the server (a private Git repository is simplest), then:

```bash
cd hazetech-automation/deploy
cp .env.example .env
cp backend.env.example backend.env
chmod 600 .env backend.env
nano .env
nano backend.env
```

Use new passwords and a new `SECRET_KEY` (`openssl rand -hex 48`), different from development.
The backend refuses to start in production with insecure cookies or non-HTTPS origins.

```bash
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml exec backend python -m app.cli create-admin
curl https://api.hazetech.online/health
```

Migrations run automatically before the backend starts. `/docs` is publicly visible; protected
routes still need a login.

## 3. Frontend (Vercel)

1. Import the repository and set **Root Directory** to `frontend`.
2. Add the variable `VITE_API_URL` = `https://api.hazetech.online`. It is read at build time, so
   redeploy after changing it.
3. Deploy and add the domain `app.hazetech.online`.

`frontend/vercel.json` handles page refreshes and security headers. If the API address changes,
change it in that file's `connect-src` too.

## 4. Check

- Sign in, refresh a deep page such as `/leads`, and sign out.
- In the browser's cookie view, `hazetech_session` is `HttpOnly`, `Secure`, `SameSite=Lax`.
- The browser console shows no blocked-content errors.
- Add a test lead, restart the server, and confirm it is still there. Then erase it.

## Backups (set up before storing real data)

With a cloud database, turn on the provider's automatic backups and practise a restore.
The commands below are only for the self-hosted option (add `--profile selfhost-db`).

```bash
cd hazetech-automation/deploy
docker compose -f docker-compose.prod.yml exec -T db pg_dump -U hazetech -Fc hazetech > "hazetech-$(date +%F).dump"
```

This is a manual copy on the same machine, which is **not** a backup plan on its own. Schedule it,
copy the files off the server with encryption and an expiry, and practise a restore into an empty
database:

```bash
docker compose -f docker-compose.prod.yml exec -T db createdb -U hazetech restore_test
docker compose -f docker-compose.prod.yml exec -T db pg_restore -U hazetech -d restore_test < hazetech-YYYY-MM-DD.dump
```

## Updating

Take a backup, then:

```bash
git pull
cd deploy && docker compose -f docker-compose.prod.yml up -d --build
```
