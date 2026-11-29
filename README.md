# JANVOICE

**Speak Your Problem. Shape Your City.**

JANVOICE is a voice-first civic incident reporting application built with FastAPI, SQLite, and a responsive browser interface. It supports citizen reports, duplicate detection, location capture, incident tracking, staff review, department queues, and resolution evidence.

The application runs locally and does not seed fictional incidents. Records are created by users and stored in a local SQLite database.

## Features

- Voice input and spoken responses through supported browser Web Speech APIs
- Text, category, severity, location, and optional GPS capture
- OpenStreetMap-based map and manual pin selection
- Transparent duplicate suggestions based on category, text similarity, and nearby location
- Personal complaint tracking by email
- Administrator command center
- Department-specific staff queues
- Status changes, reasoned audit events, and resolution evidence
- Live search, filters, and local analytics
- Persistent SQLite storage

## Technology

- Python 3.10 or later
- FastAPI
- Uvicorn
- SQLite
- Pydantic
- HTML, CSS, and JavaScript
- OpenStreetMap

## Quick Start on Windows

1. Clone the repository:

   ```powershell
   git clone https://github.com/mahithaamyleshkumar/JANVOICE.git
   cd JANVOICE
   ```

2. Configure environment variables:

   ```powershell
   Copy-Item .env.example .env
   ```

3. Open `.env` and add your own administrator and department email addresses.

4. Run the included launcher:

   ```powershell
   .\START-WINDOWS.bat
   ```

5. Open [http://127.0.0.1:8000](http://127.0.0.1:8000).

The API documentation is available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

## Manual Setup

```powershell
python -m venv .venv
.\\.venv\\Scripts\\activate
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m uvicorn app.main:app --reload
```

## macOS or Linux

```bash
./start-mac-linux.sh
```

The script creates the virtual environment, installs dependencies, and starts the development server.


```

| Variable | Purpose |
| --- | --- |
| `ADMIN_EMAILS` | Comma-separated email addresses allowed to use the administrator command center |
| `DEPARTMENT_USERS` | Semicolon-separated `email=Department name` mappings for department staff |
| `CITY_NAME` | Display name used by the application |
| `OPENAI_API_KEY` | Reserved for future optional AI integrations; not required for the current application |

Restart the server after changing `.env`. Staff email permissions are checked whenever a staff member signs in.

## Sign-In Roles

### Citizen

Citizens can submit reports, upload citizen photos, track personal reports, and confirm existing incidents.

### Department User

A department user must have an email configured in `DEPARTMENT_USERS`:

```env
DEPARTMENT_USERS=roads@example.org=Roads and Infrastructure
```

Department users can view and update only incidents assigned to their department.

### Administrator

An administrator must have an email configured in `ADMIN_EMAILS`:

```env
ADMIN_EMAILS=admin@example.com
```

Administrators can view all incidents, assign departments, and change incident statuses.

## Reporting a Civic Incident

1. Sign in as a citizen.
2. Choose or describe the issue category.
3. Enter the incident description and location.
4. Optionally capture GPS coordinates or select a map pin.
5. Choose a severity level.
6. Review and confirm the report.
7. Save the generated complaint ID to track the report.

Reports may be linked to an existing open incident. JANVOICE does not claim that a linked report is a verified duplicate; the match is labeled as a suggestion.

## Duplicate Detection

The duplicate suggestion logic uses:

- Matching report category
- Text and word similarity
- Nearby coordinates or matching landmark text
- A conservative distance threshold

Matching incidents remain separate complaint records. The system does not merge or delete citizen submissions.

## Incident Statuses

- `Reported`
- `Under Review`
- `In Progress`
- `Resolved`
- `Rejected`

Status changes require a note of at least three characters. The note is added to the incident timeline.

## Data Storage

The application stores data in:

- `app/janvoice.db` - SQLite database
- `app/uploads/` - uploaded citizen and staff images

These paths are excluded from Git. The database is created automatically on first startup.

Do not put real citizens' sensitive information into a public or internet-accessible deployment.

## API Overview

The main endpoints include:

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Check application status |
| `POST` | `/api/auth` | Sign in or create a local profile |
| `GET` | `/api/incidents` | Search and list incidents |
| `GET` | `/api/incidents/{id}` | View incident details |
| `POST` | `/api/reports` | Submit a civic report |
| `GET` | `/api/me/{email}` | View a resident's reports |
| `PATCH` | `/api/incidents/{id}` | Update status or department |
| `GET` | `/api/analytics` | Retrieve dashboard analytics |
| `GET` | `/api/config` | Retrieve public configuration state |

Interactive API documentation is available at `/docs`.

## Security and Deployment Notes

This project is a local evaluation application, not a production municipal system:

- Email profiles are used as local identities, not passwords.
- The administrator header is not a production authentication mechanism.
- SQLite is suitable for local evaluation and small deployments, but needs backup and migration controls for production.
- The application should not be exposed to the public internet without verified authentication, authorization middleware, CSRF protection, upload scanning, rate limiting, HTTPS, and a privacy review.
- Uploaded evidence is labeled as supplied by the citizen or staff member and is not independently verified.

## Deploy to Render

This repository includes a Render Blueprint in `render.yaml`.

1. Push the latest repository changes to GitHub.
2. Open the Render Dashboard and select **New > Blueprint**.
3. Connect the JANVOICE GitHub repository.
4. Render will detect `render.yaml` and ask for the secret environment values.
5. Set `ADMIN_EMAILS` and `DEPARTMENT_USERS` to the real staff addresses.
6. Apply the Blueprint and wait for the health check to pass.

The Blueprint uses Render's free web service plan and stores its database and uploads under `/tmp/janvoice-data`. This is temporary storage: reports and uploaded evidence can be lost when the service restarts, sleeps, or redeploys. The free service may also take a short time to wake up after inactivity. This setup is suitable for trying out the app, not for retaining real reports. Persistent storage requires a paid hosting plan.

The public URL will use HTTPS and can be added as a custom domain from the Render service settings.

## Troubleshooting

### Staff sign-in is denied

- Confirm `.env` is in the project root, beside `START-WINDOWS.bat`.
- Check that the email exactly matches `ADMIN_EMAILS` or `DEPARTMENT_USERS`.
- Restart the server after editing `.env`.
- Refresh the browser and sign in again.

### Port 8000 is already in use

Stop the process using port 8000, or start JANVOICE on another port:

```powershell
python -m uvicorn app.main:app --reload --port 8001
```

### Voice capture is unavailable

JANVOICE uses browser Web Speech APIs. Support varies by browser and operating system. Keyboard entry is always available.

### Map tiles do not load

The map requires internet access to load OpenStreetMap tiles. Core reporting remains available locally.

## Project Structure

```text
JANVOICE/
|-- app/
|   |-- main.py          FastAPI application and SQLite initialization
|   |-- static/          Browser interface
|   |-- uploads/         Uploaded evidence
|   `-- janvoice.db      SQLite database
|-- .env.example         Environment configuration template
|-- .gitignore
|-- README.md
|-- requirements.txt
|-- START-WINDOWS.bat
`-- start-mac-linux.sh
```
