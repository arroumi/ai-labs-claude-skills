"""
Calendar checker module for daily-briefing skill.
Supports two backends:
  1. Google Calendar API (recommended) — reads from google_calendar_token.json
  2. ICS/iCal file import — reads any .ics file exported from your calendar app
"""

import json
import os
import sys
from datetime import datetime, date, timedelta, timezone, time
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "daily-brief"
GCAL_TOKEN_FILE = CONFIG_DIR / "google_calendar_token.json"
GCAL_CREDS_FILE = CONFIG_DIR / "google_calendar_credentials.json"
ICS_FILE = CONFIG_DIR / "calendar.ics"
CALENDAR_CONFIG_FILE = CONFIG_DIR / "calendar_config.json"

# Google Calendar API scopes
SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]


# ---------------------------------------------------------------------------
# Google Calendar backend
# ---------------------------------------------------------------------------

def _get_gcal_service():
    """Build an authenticated Google Calendar service object."""
    try:
        from google.oauth2.credentials import Credentials
        from google.auth.transport.requests import Request
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
    except ImportError:
        raise ImportError(
            "Google Calendar libraries not installed.\n"
            "Run: pip install google-auth google-auth-oauthlib google-auth-httplib2 google-api-python-client"
        )

    creds = None
    if GCAL_TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(GCAL_TOKEN_FILE), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not GCAL_CREDS_FILE.exists():
                raise FileNotFoundError(
                    f"Google Calendar credentials not found at {GCAL_CREDS_FILE}.\n"
                    "Run: python3 scripts/setup.py"
                )
            flow = InstalledAppFlow.from_client_secrets_file(str(GCAL_CREDS_FILE), SCOPES)
            creds = flow.run_local_server(port=0)
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        with open(GCAL_TOKEN_FILE, "w") as f:
            f.write(creds.to_json())

    service = build("calendar", "v3", credentials=creds)
    return service


def _fetch_gcal_events(target_date):
    """Fetch events from Google Calendar for the given date."""
    service = _get_gcal_service()

    day_start = datetime.combine(target_date, time.min).astimezone(timezone.utc)
    day_end = datetime.combine(target_date, time.max).astimezone(timezone.utc)

    events_result = service.events().list(
        calendarId="primary",
        timeMin=day_start.isoformat(),
        timeMax=day_end.isoformat(),
        singleEvents=True,
        orderBy="startTime",
        maxResults=50,
    ).execute()

    raw_events = events_result.get("items", [])
    return [_parse_gcal_event(e) for e in raw_events]


def _parse_gcal_event(e):
    start = e.get("start", {})
    end = e.get("end", {})
    start_str = start.get("dateTime") or start.get("date", "")
    end_str = end.get("dateTime") or end.get("date", "")

    all_day = "dateTime" not in start

    try:
        if all_day:
            start_dt = datetime.fromisoformat(start_str)
            end_dt = datetime.fromisoformat(end_str)
            time_label = "All day"
        else:
            start_dt = datetime.fromisoformat(start_str)
            end_dt = datetime.fromisoformat(end_str)
            time_label = f"{start_dt.strftime('%H:%M')} – {end_dt.strftime('%H:%M')}"
    except ValueError:
        start_dt = None
        end_dt = None
        time_label = start_str

    attendees = [a.get("email", "") for a in e.get("attendees", [])]
    location = e.get("location", "")
    description = (e.get("description") or "")[:200]

    return {
        "title": e.get("summary", "(no title)"),
        "time_label": time_label,
        "start_dt": start_dt.isoformat() if start_dt else start_str,
        "end_dt": end_dt.isoformat() if end_dt else end_str,
        "all_day": all_day,
        "location": location,
        "attendees": attendees,
        "description_preview": description,
        "meet_link": e.get("hangoutLink", ""),
        "status": e.get("status", "confirmed"),
    }


# ---------------------------------------------------------------------------
# ICS / iCal backend
# ---------------------------------------------------------------------------

def _fetch_ics_events(target_date):
    """Parse a local ICS file and return events for the given date."""
    try:
        import icalendar
        from recurring_ical_events import of as recurring_of
    except ImportError:
        raise ImportError(
            "ICS libraries not installed.\n"
            "Run: pip install icalendar recurring-ical-events"
        )

    if not ICS_FILE.exists():
        raise FileNotFoundError(
            f"ICS calendar file not found at {ICS_FILE}.\n"
            "Export your calendar as .ics and place it there, or set up Google Calendar."
        )

    with open(ICS_FILE, "rb") as f:
        cal = icalendar.Calendar.from_ical(f.read())

    day_start = datetime.combine(target_date, time.min)
    day_end = datetime.combine(target_date, time.max)

    raw_events = recurring_of(cal).between(day_start, day_end)
    events = []
    for component in raw_events:
        dtstart = component.get("dtstart").dt
        dtend = component.get("dtend").dt if component.get("dtend") else dtstart

        all_day = isinstance(dtstart, date) and not isinstance(dtstart, datetime)
        if all_day:
            time_label = "All day"
            start_dt = datetime.combine(dtstart, time.min)
            end_dt = datetime.combine(dtend, time.min)
        else:
            if dtstart.tzinfo:
                dtstart = dtstart.astimezone().replace(tzinfo=None)
            if dtend.tzinfo:
                dtend = dtend.astimezone().replace(tzinfo=None)
            time_label = f"{dtstart.strftime('%H:%M')} – {dtend.strftime('%H:%M')}"
            start_dt = dtstart
            end_dt = dtend

        summary = str(component.get("summary", "(no title)"))
        location = str(component.get("location", ""))
        description = str(component.get("description", ""))[:200]

        events.append({
            "title": summary,
            "time_label": time_label,
            "start_dt": start_dt.isoformat(),
            "end_dt": end_dt.isoformat(),
            "all_day": all_day,
            "location": location,
            "attendees": [],
            "description_preview": description,
            "meet_link": "",
            "status": "confirmed",
        })

    events.sort(key=lambda e: e["start_dt"])
    return events


# ---------------------------------------------------------------------------
# Conflict detection
# ---------------------------------------------------------------------------

def _detect_conflicts(events):
    """Find overlapping timed events (all-day events are excluded)."""
    timed = [e for e in events if not e["all_day"]]
    conflicts = []
    for i in range(len(timed)):
        for j in range(i + 1, len(timed)):
            a, b = timed[i], timed[j]
            try:
                a_start = datetime.fromisoformat(a["start_dt"])
                a_end = datetime.fromisoformat(a["end_dt"])
                b_start = datetime.fromisoformat(b["start_dt"])
                b_end = datetime.fromisoformat(b["end_dt"])
                if a_start < b_end and b_start < a_end:
                    conflicts.append({
                        "event_a": a["title"],
                        "event_b": b["title"],
                        "overlap": f"{max(a_start, b_start).strftime('%H:%M')} – {min(a_end, b_end).strftime('%H:%M')}",
                    })
            except ValueError:
                pass
    return conflicts


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_calendar_config():
    """Load calendar backend preference from config."""
    if CALENDAR_CONFIG_FILE.exists():
        with open(CALENDAR_CONFIG_FILE) as f:
            return json.load(f)
    return {"backend": "google"}  # default


def get_todays_schedule(target_date=None):
    """
    Fetch today's calendar events and detect conflicts.
    Returns dict with events list and conflicts list.
    """
    if target_date is None:
        target_date = date.today()

    config = get_calendar_config()
    backend = config.get("backend", "google")

    if backend == "ics":
        events = _fetch_ics_events(target_date)
    else:
        events = _fetch_gcal_events(target_date)

    conflicts = _detect_conflicts(events)

    return {
        "date": target_date.isoformat(),
        "events": events,
        "conflicts": conflicts,
        "event_count": len(events),
    }


if __name__ == "__main__":
    result = get_todays_schedule()
    print(json.dumps(result, indent=2, default=str))
