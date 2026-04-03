#!/usr/bin/env python3
"""
Daily Briefing Generator
Fetches unread emails and today's calendar events, then compiles a
'Daily Brief — YYYY-MM-DD.md' file on the user's Desktop.

Usage:
    python3 daily_brief.py            # run for today
    python3 daily_brief.py --dry-run  # print to stdout instead of saving
"""

import argparse
import json
import os
import sys
import traceback
from datetime import date, datetime
from pathlib import Path

# Ensure scripts directory is importable
SCRIPTS_DIR = Path(__file__).parent
sys.path.insert(0, str(SCRIPTS_DIR))


def get_desktop_path():
    """Return the platform-appropriate Desktop path."""
    desktop = Path.home() / "Desktop"
    if not desktop.exists():
        desktop.mkdir(parents=True, exist_ok=True)
    return desktop


def format_email_section(email_data):
    """Render the Urgent Emails section as markdown."""
    lines = ["## 1. Urgent Emails\n"]

    total = email_data.get("total_unread", 0)
    flagged = email_data.get("flagged", [])
    other_count = email_data.get("other_unread_count", 0)
    error = email_data.get("error")

    if error:
        lines.append(f"> ⚠️ Could not fetch emails: {error}\n")
        return "\n".join(lines)

    lines.append(f"**{total} unread email(s)** in the last 24 hours — "
                 f"**{len(flagged)} flagged** (urgent / needs reply)\n")

    if not flagged:
        lines.append("_No urgent or action-required emails found._\n")
    else:
        for i, em in enumerate(flagged, 1):
            flags = []
            if em.get("is_urgent"):
                flags.append("🔴 URGENT")
            if em.get("needs_reply"):
                flags.append("💬 REPLY NEEDED")
            flag_str = " · ".join(flags)

            lines.append(f"### {i}. {em['subject']}")
            lines.append(f"- **From:** {em['sender']}")
            lines.append(f"- **Received:** {em['received_at']}")
            lines.append(f"- **Flags:** {flag_str}")
            if em.get("flag_reasons"):
                lines.append(f"- **Why flagged:** {'; '.join(em['flag_reasons'])}")
            if em.get("body_preview"):
                preview = em["body_preview"][:200].replace("\n", " ").strip()
                lines.append(f"- **Preview:** _{preview}…_")
            lines.append("")

    if other_count > 0:
        lines.append(f"> 📬 {other_count} other unread email(s) not flagged — check your inbox for the full list.\n")

    return "\n".join(lines)


def format_calendar_section(cal_data):
    """Render the Today's Schedule section as markdown."""
    lines = ["## 2. Today's Schedule\n"]

    error = cal_data.get("error")
    if error:
        lines.append(f"> ⚠️ Could not fetch calendar: {error}\n")
        return "\n".join(lines)

    events = cal_data.get("events", [])
    conflicts = cal_data.get("conflicts", [])
    event_date = cal_data.get("date", date.today().isoformat())

    try:
        display_date = datetime.fromisoformat(event_date).strftime("%A, %B %d %Y")
    except ValueError:
        display_date = event_date

    lines.append(f"**{display_date}** — {len(events)} event(s) scheduled\n")

    if conflicts:
        lines.append("### ⚠️ Scheduling Conflicts\n")
        for c in conflicts:
            lines.append(f"- **{c['event_a']}** overlaps with **{c['event_b']}** "
                         f"(overlap: {c['overlap']})")
        lines.append("")

    if not events:
        lines.append("_No events scheduled for today._\n")
    else:
        lines.append("### Events\n")
        for ev in events:
            title = ev["title"]
            time_label = ev["time_label"]
            location = ev.get("location", "")
            meet_link = ev.get("meet_link", "")
            attendees = ev.get("attendees", [])
            desc = ev.get("description_preview", "")

            lines.append(f"**{time_label}** — {title}")
            if location:
                lines.append(f"  - 📍 {location}")
            if meet_link:
                lines.append(f"  - 🔗 [Join meeting]({meet_link})")
            if attendees:
                att_str = ", ".join(attendees[:5])
                if len(attendees) > 5:
                    att_str += f" +{len(attendees) - 5} more"
                lines.append(f"  - 👥 {att_str}")
            if desc:
                lines.append(f"  - _{desc.strip()[:120]}_")
            lines.append("")

    return "\n".join(lines)


def derive_top_priorities(email_data, cal_data):
    """Auto-derive top priorities from emails and calendar."""
    priorities = []

    # Priority from conflicts
    conflicts = cal_data.get("conflicts", [])
    for c in conflicts:
        priorities.append(
            f"⚠️ Resolve scheduling conflict: **{c['event_a']}** vs **{c['event_b']}** ({c['overlap']})"
        )

    # Priority from urgent emails
    flagged = email_data.get("flagged", [])
    for em in flagged:
        if em.get("is_urgent"):
            priorities.append(f"🔴 Respond urgently to: **{em['subject']}** — from {em['sender']}")
        elif em.get("needs_reply"):
            priorities.append(f"💬 Reply to: **{em['subject']}** — from {em['sender']}")

    # Priority from early/important calendar events
    events = cal_data.get("events", [])
    for ev in events:
        title = ev["title"].lower()
        if any(kw in title for kw in ["standup", "meeting", "interview", "presentation",
                                       "review", "deadline", "demo", "call"]):
            priorities.append(f"📅 Prepare for: **{ev['title']}** at {ev['time_label']}")

    return priorities[:8]  # cap at 8


def format_priorities_section(priorities):
    """Render the Top Priorities section."""
    lines = ["## 3. Top Priorities\n"]
    if not priorities:
        lines.append("_No urgent priorities automatically detected. Check emails and calendar above._\n")
    else:
        for p in priorities:
            lines.append(f"- {p}")
        lines.append("")
    return "\n".join(lines)


def build_briefing(email_data, cal_data, target_date=None):
    """Assemble the full daily briefing document."""
    if target_date is None:
        target_date = date.today()

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    date_str = target_date.strftime("%A, %B %d, %Y")

    header = f"""# Daily Brief — {target_date.isoformat()}

> Generated automatically at {now_str}

---

"""
    email_section = format_email_section(email_data)
    cal_section = format_calendar_section(cal_data)

    priorities = derive_top_priorities(email_data, cal_data)
    priority_section = format_priorities_section(priorities)

    footer = "\n---\n_Generated by the Daily Briefing skill. Have a productive day!_\n"

    return header + email_section + "\n---\n\n" + cal_section + "\n---\n\n" + priority_section + footer


def run(dry_run=False):
    today = date.today()
    filename = f"Daily Brief — {today.isoformat()}.md"

    # --- Fetch emails ---
    email_data = {}
    try:
        from email_checker import get_flagged_emails
        email_data = get_flagged_emails(hours_back=24)
    except FileNotFoundError as e:
        email_data = {"error": str(e), "total_unread": 0, "flagged": [], "other_unread_count": 0}
    except ImportError as e:
        email_data = {"error": f"Missing dependency: {e}", "total_unread": 0, "flagged": [], "other_unread_count": 0}
    except Exception as e:
        email_data = {"error": f"Unexpected error: {e}", "total_unread": 0, "flagged": [], "other_unread_count": 0}

    # --- Fetch calendar ---
    cal_data = {}
    try:
        from calendar_checker import get_todays_schedule
        cal_data = get_todays_schedule(today)
    except FileNotFoundError as e:
        cal_data = {"error": str(e), "events": [], "conflicts": [], "date": today.isoformat()}
    except ImportError as e:
        cal_data = {"error": f"Missing dependency: {e}", "events": [], "conflicts": [], "date": today.isoformat()}
    except Exception as e:
        cal_data = {"error": f"Unexpected error: {e}", "events": [], "conflicts": [], "date": today.isoformat()}

    # --- Build document ---
    document = build_briefing(email_data, cal_data, today)

    if dry_run:
        print(document)
        return

    # --- Save to Desktop ---
    desktop = get_desktop_path()
    output_path = desktop / filename
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(document)

    print(f"✅ Daily brief saved: {output_path}")
    print(f"   📧 Emails: {email_data.get('total_unread', 0)} unread, "
          f"{len(email_data.get('flagged', []))} flagged")
    print(f"   📅 Events: {cal_data.get('event_count', len(cal_data.get('events', [])))}, "
          f"{len(cal_data.get('conflicts', []))} conflict(s)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate daily briefing document")
    parser.add_argument("--dry-run", action="store_true",
                        help="Print to stdout instead of saving to Desktop")
    args = parser.parse_args()
    run(dry_run=args.dry_run)
