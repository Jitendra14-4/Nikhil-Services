# N.M. Infotech – Computer & Laptop Services (Flask + SQLite)

```
backend/app.py            Flask REST API + SQLite database (enquiries.db is created automatically)
backend/requirements.txt  Python packages
frontend/index.html       Website (3D, services, resume, contact form)
frontend/admin.html       Page to read your enquiries (/admin)
```

## Run locally
1. Put your CV in `frontend/` and name it `resume.pdf`.
2. Open a terminal in `backend/` and run:
```
pip install -r requirements.txt
set ADMIN_TOKEN=choose-a-long-secret        (Windows)   |   export ADMIN_TOKEN=choose-a-long-secret   (Mac/Linux)
python app.py
```
3. Open http://localhost:5000 – the contact form now saves to the database.
4. View enquiries at http://localhost:5000/admin using your ADMIN_TOKEN.

## API
- `POST /api/contact` – JSON: name, email, phone, service, message (validated, rate-limited)
- `GET /api/enquiries` – header `X-Admin-Token` (list)
- `PATCH /api/enquiries/<id>` – header `X-Admin-Token`, JSON `{"status":"new|contacted|closed"}`
- `GET /api/health`

## Email alerts (optional)
Set SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, NOTIFY_TO (see `.env.example`). Without them enquiries are only stored.

## Going live
Use a host that runs Python (Render, Railway, PythonAnywhere, a VPS): start command `gunicorn app:app` from `backend/`, set ADMIN_TOKEN, and keep `enquiries.db` on persistent storage. Static-only hosts (GitHub Pages, Netlify) cannot run the backend.
