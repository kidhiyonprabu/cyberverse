# CyberVerse AI — Hackathon Demo Script

1. Start the app:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
flask run
```

2. Create an admin user:

- Open `/register` and create user `admin` (use any password).

3. Admin: open `/admin` and add a custom mission.

4. User flow:
- Register a user, login
- Visit `/missions` and run quick missions (phishing, password)
- Visit `/cybertwin` and investigate the `Reception` room to contain the incident
- Visit `/soc` to view simulated alerts
- Visit `/mentor` to ask the AI mentor questions (set `OPENAI_API_KEY` to enable)
- Generate a certificate at `/generate_certificate`

5. Judging highlights:
- Story-driven Cyber Twin Office simulation
- AI Mentor with optional LLM integration and tailored feedback
- SOC dashboard and incident playbook
- Gamification with XP, badges, leaderboard, and printable certificates
