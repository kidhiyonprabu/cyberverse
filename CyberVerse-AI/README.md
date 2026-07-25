# CyberVerse AI

Interactive Breach and Attack Simulation (BAS) Training Platform

This repository contains a lightweight Flask prototype for interactive cybersecurity training. It includes mission simulations, a stubbed AI mentor, and basic user management.

Run locally:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
export FLASK_APP=app.py
flask run
```

If your system does not have pip or venv installed, use Docker:

```bash
docker build -t cyberverse-ai .
docker run -p 5000:5000 cyberverse-ai
```

Or with docker-compose:

```bash
docker compose up --build
```

Then open: `http://127.0.0.1:5000`

Environment variables:
- `DATABASE_URL` to override the SQLite path
- `OPENAI_API_KEY` to enable AI mentor responses
- `ADMIN_PASSWORD` to set the default admin password for demo mode
- `ADMIN_EMAIL` to set the seeded admin email address

The demo now includes mission-specific scoring, admin seeding, certificate download, and environment-backed configuration.
