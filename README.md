# JANVOICE
### Speak Your Problem. Shape Your City.

A runnable, voice-first civic issue reporting and incident intelligence application. The app does not bundle fabricated records or pretend to connect to a municipality. First run starts with an empty persistent SQLite database. Citizen submissions are real records stored locally; configure an administrator address to enable the real review workflow.

## Run from VS Code (Windows)
1. Install Python 3.10+.
2. Extract this ZIP and open the `JANVOICE` folder in VS Code.
3. Open `.env.example`, set `ADMIN_EMAILS` to an email you control, then save a copy as `.env`. The server checks this allowlist at every staff sign-in, including for profiles that already exist. The app is local and intended for evaluation; see Security below before internet deployment.
4. Run `START-WINDOWS.bat`, or in the VS Code terminal run `python -m venv .venv`, activate it, `pip install -r requirements.txt`, then `python -m uvicorn app.main:app --reload`.
5. Visit http://127.0.0.1:8000. API docs: http://127.0.0.1:8000/docs.

On first start the app installs Python dependencies and initializes `app/janvoice.db`. Internet access is only required to install packages and load OpenStreetMap tiles. No API key is required for core reporting, database persistence, browser speech recognition/synthesis, transparent duplicate suggestions, or the administrator workflow.

## What works
- Citizen account/profile creation, complaint draft/confirmation, persistent complaint IDs, personal tracking.
- Voice capture and spoken responses using the browser's Web Speech APIs where supported. Users can edit the transcript before submission. Browser support and language coverage vary; keyboard input is always available.
- GPS capture (with explicit browser permission), manual location, OpenStreetMap map display.
- Incident clustering suggestions based on matching category and nearby coordinates (or exact location text) plus text overlap. This is a transparent heuristic; every citizen report stays linked separately. It is not represented as semantic AI.
- Explainable urgency score based on severity, report count and age, recalculated from database records.
- Admin review/status/department changes, reasoned audit events, and uploaded resolution evidence. Evidence is explicitly labeled administrator supplied, not independently verified.
- Live search/filtering and analytics from actual database contents. Empty state is shown until real submissions exist.

## Real integrations and limitations
No municipal API is included because the brief supplied no authorized service endpoint or credentials. Statuses represent local platform records only. OpenStreetMap is used for map tiles and the app does not claim an official geocoder. Speech depends on the browser and often its speech service; the app reports unsupported browser behavior instead of simulating a microphone. AI credentials are not required by the working core; no fake AI calls are made. Optional AI integrations should be enabled only with an actual provider endpoint and credentials.

## Data and privacy
SQLite database: `app/janvoice.db`. Uploaded evidence: `app/uploads/`. Both are local and persistent. Do not collect sensitive personal data in a public deployment without a privacy policy, retention controls, secure authentication, rate limiting, and encrypted transport.

## Security before deployment
This package is a local demo/evaluation build. Email-based profiles are not password authentication, and the admin header is not a production identity system. Do not expose it to the public internet as-is. A production launch requires verified authentication (for example an OIDC provider), authorization middleware, CSRF protections where applicable, upload scanning/limits, database backups, HTTPS, rate limits and a privacy review.

## Project
- `app/main.py` FastAPI API and SQLite schema initialization
- `app/static/` responsive front end
- `.env.example` configuration template
- `START-WINDOWS.bat` / `start-mac-linux.sh` launch helpers

## Role-specific sign-in and command center
Use the dedicated **Department sign-in** destination in the left rail for service staff. Use **Command center** for the administrator portal. The profile button also lets residents and staff switch workspaces. Role selection does not grant permissions by itself; the server checks the email against `.env`.

1. Copy `.env.example` to `.env` in the project root.
2. Replace the example emails with addresses you control. `ADMIN_EMAILS` accepts comma-separated administrator addresses. `DEPARTMENT_USERS` accepts semicolon-separated `email=Department name` entries.
3. Restart the server after changing `.env`.
4. Select the relevant sign-in destination, then enter your name and configured email. Existing accounts are re-evaluated against the current allowlist at sign-in, so you do not need to delete the database or recreate your profile.

Example:
```env
ADMIN_EMAILS=your.name@example.org
DEPARTMENT_USERS=roads.team@example.org=Roads and Infrastructure;water.team@example.org=Water Supply
```

Administrators see the citywide action queue and can assign a department while changing status. Department users only see and update incidents assigned to their configured department. Citizens can submit and track their own reports. A department queue will be empty until an administrator assigns incidents to that department.

### If staff sign-in is denied
- Confirm `.env` is in the same `JANVOICE` folder as `START-WINDOWS.bat`.
- Check the email spelling and the role list above.
- Stop and restart `START-WINDOWS.bat`; environment changes are read when the server starts.
- Refresh the page and choose the staff role again. The API returns a direct reason if the email is not configured.

The account form in this local evaluation build identifies users by email and is not password or identity-provider authentication. Do not use it as a public municipal access-control system without adding verified SSO/password authentication.


If a status update is rejected, enter a reason of at least 3 characters in the update note. JANVOICE now validates that field before sending and displays backend validation messages in readable form.

## Refined citizen location and evidence
The report screen can request a fresh, high-accuracy browser GPS reading (`maximumAge=0`) and keeps the best fix for up to 18 seconds, stopping early when the device reports 15 m accuracy or better. JANVOICE displays the coordinates to seven decimal places and stores the device-reported accuracy in metres. GPS is a device estimate, not a promise of survey-grade precision. Residents can tap the OpenStreetMap picker to adjust a pin manually. Location is optional; a landmark can be entered without sharing coordinates. Citizen photographs are previewed and uploaded only after the report confirmation, with an 8 MB limit.

## Demo flow for a live presentation
Use a fresh real report entered during the demo. Sign in as a resident, submit a report with a chosen landmark and GPS or map pin, then submit a second nearby report in the same issue category to show duplicate linking. Sign in with the configured administrator address, assign that incident to a department, and sign in through the dedicated **Department sign-in** side-rail destination to show the assigned queue. Record a reasoned status change and attach resolution evidence. Demonstrate tracking with the resident email. All displayed records come from those submissions; the app does not seed fictional incidents.

The map picker and GPS accuracy are visible to staff in the incident details, so the team can distinguish an on-device GPS estimate from a manually selected map pin.


For the included example mapping, sign in as oads@example.org (enter only the email, not the =Roads and Infrastructure part). The Department access page now shows the loaded department count and department names from the running server, which helps spot an old server or the wrong .env file.
