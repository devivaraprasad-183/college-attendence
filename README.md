# Attendance ECE-4

Attendance ECE-4 reads attendance from the Vignan Institute student portal. Each student signs in with their own portal account; the app does not use a shared account or save credentials.

## Run locally

Use Python 3.10 or newer:

```powershell
cd college-attendance
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m uvicorn app:app --reload
```

Open `http://127.0.0.1:8000` in your browser. Keep the server on your own computer; if you host it for other people, use HTTPS and protect access to the app.

The portal's page layout and login controls can change. If sign-in or the attendance report stops loading, open the college portal directly to verify your account and report, then try AttendX again.

## Attendance insights

The dashboard calculates its overall estimates from attended and held period counts, not rounded percentages. At the 75% target, safe skips are `max(0, floor((attended - 0.75 * held) / 0.75))`; recovery periods are `ceil((0.75 * held - attended) / 0.25)`. Recovery is shown only below target, with the projected percentage after those periods. Subject cards show attendance status, percentage, and period counts without individual skip or recovery estimates. Overall skip guidance is an aggregate, so review subject attendance before choosing which classes to miss.
