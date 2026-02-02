# Reportini Backend

## Setup
1. Create a Neon Postgres project.
2. Copy `.env.example` to `.env` and fill in `DATABASE_URL`, `JWT_SECRET`, and SMTP settings.
3. If tables already exist, run the SQL below to add verification fields:
   - `ALTER TABLE users ADD COLUMN IF NOT EXISTS is_verified boolean default false;`
   - `CREATE TABLE IF NOT EXISTS email_verifications (id uuid primary key, user_id uuid not null, code varchar(10) not null, expires_at timestamptz not null, created_at timestamptz default now());`
   - `ALTER TABLE reports ADD COLUMN IF NOT EXISTS is_critical boolean default false;`
   - `ALTER TABLE notifications ADD COLUMN IF NOT EXISTS is_critical boolean default false;`
4. (Optional) Run `schema.sql` manually if you don't want auto-create.
4. Create a virtual env and install dependencies:
   - `python -m venv .venv`
   - `./.venv/Scripts/activate`
   - `pip install -r requirements.txt`
5. Start the API:
   - `uvicorn app.main:app --reload`

## Endpoints
- `GET /health`
- `POST /v1/auth/register`
- `POST /v1/auth/login`
- `POST /v1/auth/admin-login`
- `POST /v1/auth/verify`
- `POST /v1/auth/resend-code`
- `POST /v1/reports`
- `GET /v1/reports`
- `GET /v1/reports/{id}`
- `POST /v1/reports/{id}/accept`
- `POST /v1/reports/{id}/decline`
- `POST /v1/reports/{id}/resolve`
- `POST /v1/notifications`
- `GET /v1/notifications`
- `POST /v1/notifications/{id}/read`
- `GET /v1/pollution-types`
