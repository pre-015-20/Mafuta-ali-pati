# ⛽ Pali Mafuta? — Malawi Fuel Tracker v2

A Flask MVP for crowdsourced fuel availability in Malawi.

## What's improved
- Mobile-first Bootstrap interface
- City and fuel filters
- Separate Petrol/Diesel reports
- Report freshness window (6 hours)
- Photo evidence upload
- Admin login and approve/reject workflow
- Call and Google Maps directions links
- Health endpoint for deployment monitoring
- Render-ready `Procfile` and Gunicorn
- Fuel price values are configurable instead of pretending hard-coded values are current official prices

## Run locally
```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```
Open `http://127.0.0.1:5000`.

## Admin credentials
Default development credentials are `admin` / `change-me`. **Change them before deployment.**
Set environment variables:
- `SECRET_KEY`
- `ADMIN_USERNAME`
- `ADMIN_PASSWORD`
- `PORT` (optional; hosting platforms normally set this)
- `PRICE_PETROL`, `PRICE_DIESEL`, `PRICE_PARAFFIN`, `PRICE_LPG` when verified official prices are available

## Important production upgrades still needed
SQLite is suitable for an MVP, but a public multi-user deployment should migrate to PostgreSQL, add CSRF protection, validate image types/sizes, rate-limit reports, hash admin passwords, and use a persistent object store for uploaded photos.
