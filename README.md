# Badminton Tracker

A Flask web app for tracking badminton matches, player analytics, attendance, and team management. Supports singles and doubles scoring, player-wise analytics with date filters, and admin features (player registration/deregistration, password reset).

---

## Table of Contents

- [Prerequisites](#prerequisites)
- [Local Setup](#local-setup)
- [Deploy to Fly.io](#deploy-to-flyio)
- [Using the App](#using-the-app)
- [Environment Variables](#environment-variables)
- [Troubleshooting](#troubleshooting)

---

## Prerequisites

- **Python 3.10+**
- **Git**
- **Fly.io account** – [Sign up](https://fly.io/app/sign-up) and install the [Fly CLI](https://fly.io/docs/hands-on/install-flyctl/)

For local development only, Python and Git are enough.

---

## Local Setup

### 1. Clone and enter the project

```bash
git clone https://github.com/mvsrinivasreddy/Badminton_Tracker.git
cd Badminton_Tracker
```

### 2. Create a virtual environment

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS / Linux
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Set up the database

```bash
# Create tables and run migrations
flask db upgrade
```

### 5. Run the app

```bash
python run.py
```

The app will be available at **http://127.0.0.1:8080** (or the port shown in the terminal; default is 8080).

### Optional: environment variables (local)

Create a `.env` file in the project root (or export variables) if you want to override defaults:

- `SECRET_KEY` – used for sessions and CSRF (defaults to a dev value if unset)
- `DATABASE_URL` – database URL (defaults to `sqlite:///app.db`)

---

## Deploy to Fly.io

The app is configured for Fly.io with a **persistent volume** for the SQLite database.

### 1. Install and log in to Fly CLI

```bash
# Install (macOS / Linux)
curl -L https://fly.io/install.sh | sh

# Windows (PowerShell)
powershell -Command "iwr https://fly.io/install.ps1 -useb | iex"

# Log in
fly auth login
```

### 2. Create the Fly app (first-time only)

From the project root:

```bash
fly launch
```

When prompted:

- **App name:** choose a name (e.g. `your-badminton-tracker`) or leave default.
- **Region:** pick one close to you (e.g. `bog`, `iad`, `lhr`).
- **PostgreSQL:** say **No** (the app uses SQLite on a volume).
- **Redis:** **No**.
- **Deploy now:** **No** (we’ll set secrets and volume first).

### 3. Create a persistent volume for the database

```bash
fly volumes create data --region <your-region> --size 1
```

Use the same `--region` you chose in `fly launch`. The app stores the SQLite file at `/data/app.db`.

### 4. Attach the volume in `fly.toml`

Ensure `fly.toml` has a `[[mounts]]` section like this (configuration may already be present):

```toml
[[mounts]]
  source = 'data'
  destination = '/data'
```

`source` must match the volume name you created (e.g. `data`).

### 5. Set secrets

Set a strong `SECRET_KEY` for production:

```bash
fly secrets set SECRET_KEY="your-long-random-secret-key"
```

Generate a random value (e.g. `python -c "import secrets; print(secrets.token_hex(32))"`) and use that.

### 6. Deploy

```bash
fly deploy
```

The Dockerfile builds the image, and the entrypoint runs `flask db upgrade` then starts **Gunicorn** on port **8080**.

### 7. Open the app

```bash
fly open
```

Or use the HTTPS URL shown in the deploy output (e.g. `https://your-app-name.fly.dev`).

---

## Using the App

1. **First visit:** Register the first user; they become **admin**.
2. **Login:** Use your email and password.
3. **Players:** Register players (and optionally teams) via the UI.
4. **Matches:** Log singles and doubles matches; scores are stored for analytics.
5. **Analytics:** View player-wise analytics with filters (Today, Yesterday, This week, custom date range).
6. **Attendance:** Record and view attendance reports.
7. **Admin:** Manage players (register/deregister, re-enable), reset passwords, etc.

---

## Environment Variables

| Variable        | Description                                      | Default (local)     |
|----------------|--------------------------------------------------|---------------------|
| `SECRET_KEY`   | Flask secret key (sessions, CSRF)                | Dev default         |
| `DATABASE_URL` | Database URL                                    | `sqlite:///app.db`  |
| `FLASK_ENV`    | `development` or `production`                    | Set in Dockerfile   |
| `PORT`         | Server port (Fly uses 8080 internally)          | `8080`              |

**Fly.io:** `DATABASE_URL` is set in the Dockerfile to `sqlite:////data/app.db`. Override via `fly secrets set` only if you switch to another database.

---

## Troubleshooting

### Local

- **`ModuleNotFoundError`:** Activate the venv and run `pip install -r requirements.txt` again.
- **Database errors:** Run `flask db upgrade`. If issues persist, remove `app.db` and run it again (you’ll lose local data).
- **Port in use:** Change the port in `run.py` or set `PORT` in the environment.

### Fly.io

- **App crashes on startup:** Check logs with `fly logs`. Ensure the volume exists, is in the same region as the app, and `fly.toml` has the correct `[[mounts]]` config.
- **“Volume not found” / mount errors:** Confirm the volume name in `fly volumes list` matches the `source` in `fly.toml`.
- **502 Bad Gateway:** The app may be failing before binding to 8080. Check `fly logs` and that Gunicorn is started on `0.0.0.0:8080` (as in `entrypoint.sh`).
- **CSRF or session issues:** Ensure `SECRET_KEY` is set via `fly secrets set SECRET_KEY=...` and redeploy.

### Useful Fly commands

```bash
fly logs          # Stream logs
fly status        # App status
fly ssh console   # SSH into the VM
fly volumes list  # List volumes
fly secrets list  # List secrets (values hidden)
```

---

## Project structure

```
├── app/
│   ├── __init__.py    # Flask app factory
│   ├── forms.py       # WTForms
│   ├── models.py      # SQLAlchemy models
│   ├── routes.py      # Views and API
│   └── templates/     # Jinja2 HTML
├── migrations/        # Flask-Migrate
├── Dockerfile         # Image for Fly.io
├── fly.toml           # Fly.io app config
├── entrypoint.sh      # Migrations + Gunicorn
├── run.py             # Local run + backups
├── config.py          # Config
└── requirements.txt
```

---

## License

Use and modify as needed for your own tracking setup.
