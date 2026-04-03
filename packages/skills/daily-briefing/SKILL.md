---
name: daily-briefing
description: >
  Use this skill when the user asks to generate a daily briefing, morning summary,
  or daily digest combining unread emails and calendar events. Also triggers when
  setting up automated daily briefing routines, configuring email/calendar access
  for morning digests, or asking about 'Daily Brief' documents. Checks unread emails
  from the last 24 hours for urgency, fetches today's calendar events and conflicts,
  then compiles everything into a 'Daily Brief — YYYY-MM-DD.md' file on the Desktop.
---

# Daily Briefing Skill

## Overview

This skill generates a structured daily briefing document every morning, combining:
- **Unread emails** from the last 24 hours, flagged by urgency or reply-needed status
- **Today's calendar events** with conflict detection
- **Top priorities** auto-derived from the above

Output is saved to `~/Desktop/Daily Brief — YYYY-MM-DD.md` and is formatted with three
sections: Urgent Emails, Today's Schedule, and Top Priorities.

## First-Time Setup

When the user invokes this skill for the first time, run the interactive setup wizard:

```bash
python3 [SKILL_DIR]/scripts/setup.py
```

Replace `[SKILL_DIR]` with the absolute path to this skill's directory.

The wizard handles:
1. Email credentials (IMAP — works with Gmail, Outlook, Yahoo, iCloud, or any IMAP server)
2. Calendar access (Google Calendar API or ICS file import)
3. Automatic 8am cron job installation

### Gmail-Specific Note

Gmail requires an **App Password** (not your regular password):
1. Enable 2-Step Verification at https://myaccount.google.com/security
2. Go to **Security → App Passwords**
3. Generate a password for "Mail"
4. Use that 16-character password in the setup wizard

### Google Calendar API Setup

1. Go to https://console.cloud.google.com/
2. Create or select a project
3. Enable the **Google Calendar API**
4. Go to **Credentials → Create Credentials → OAuth 2.0 Client ID**
5. Application type: **Desktop app**
6. Download the JSON file
7. Provide its path when prompted by the setup wizard

### ICS File Alternative

If you don't want to configure the Google Calendar API:
1. Export your calendar as `.ics` from any calendar app
2. Place the file at `~/.config/daily-brief/calendar.ics`

**Note:** ICS files are static snapshots — re-export periodically for fresh data.

## Running the Daily Brief

### On Demand

```bash
python3 [SKILL_DIR]/scripts/daily_brief.py
```

Saves to `~/Desktop/Daily Brief — YYYY-MM-DD.md`.

### Dry Run (Preview in Terminal)

```bash
python3 [SKILL_DIR]/scripts/daily_brief.py --dry-run
```

### Automated Daily at 8am

The setup wizard installs this cron job automatically:

```
0 8 * * * /usr/bin/python3 /path/to/scripts/daily_brief.py >> ~/.config/daily-brief/daily_brief.log 2>&1
```

To check the installed cron job:
```bash
crontab -l
```

To edit it manually:
```bash
crontab -e
```

Logs are written to `~/.config/daily-brief/daily_brief.log`.

## Workflow

### Step 1: Check if Setup is Complete

```bash
# Check for email credentials
ls ~/.config/daily-brief/email_credentials.json

# Check for calendar config
ls ~/.config/daily-brief/calendar_config.json
```

If either file is missing, guide the user through setup:

```bash
python3 [SKILL_DIR]/scripts/setup.py
```

### Step 2: Run the Briefing

```bash
python3 [SKILL_DIR]/scripts/daily_brief.py
```

### Step 3: Verify Output

The file is saved to the Desktop with the date in the filename:
```
~/Desktop/Daily Brief — 2026-04-03.md
```

### Step 4: Confirm Cron Job

Check the cron is active:
```bash
crontab -l | grep daily_brief
```

## Output Format

The generated document has three sections:

```markdown
# Daily Brief — 2026-04-03

> Generated automatically at 2026-04-03 08:00

---

## 1. Urgent Emails

**12 unread email(s)** in the last 24 hours — **3 flagged**

### 1. Q2 Budget Approval — Action Required
- **From:** finance@company.com
- **Received:** 2026-04-02 17:30 UTC
- **Flags:** 🔴 URGENT · 💬 REPLY NEEDED
- **Why flagged:** urgent keywords: action required; reply requested: please reply
- **Preview:** _Hi, the Q2 budget needs your sign-off by 5pm today..._

---

## 2. Today's Schedule

**Friday, April 03 2026** — 4 event(s) scheduled

### ⚠️ Scheduling Conflicts
- **Team Standup** overlaps with **1:1 with Manager** (overlap: 10:00 – 10:15)

### Events

**09:00 – 09:30** — Morning Standup
  - 🔗 [Join meeting](https://meet.google.com/...)
  - 👥 alice@co.com, bob@co.com

---

## 3. Top Priorities

- ⚠️ Resolve scheduling conflict: Team Standup vs 1:1 with Manager
- 🔴 Respond urgently to: Q2 Budget Approval
- 💬 Reply to: Interview Scheduling Request
- 📅 Prepare for: Team Standup at 09:00 – 09:30
```

## Urgency Detection

Emails are flagged automatically based on keyword matching:

**Urgent flags** triggered by words like:
`urgent`, `asap`, `immediately`, `action required`, `critical`, `deadline`, `time sensitive`

**Reply-needed flags** triggered by:
`please reply`, `let me know`, `can you`, `your thoughts`, `confirm`, `rsvp`, `feedback?`

## Troubleshooting

### Email connection fails
- **Gmail:** Ensure you used an App Password, not your account password
- **Outlook:** Enable IMAP in Outlook settings: `Settings → View all Outlook settings → Mail → Sync email`
- **Yahoo:** Generate an app password at Account Security settings
- **Custom server:** Verify the IMAP hostname and port (usually 993 for SSL)

### No calendar events showing
- **Google Calendar:** Re-run setup to refresh the OAuth token: `python3 scripts/setup.py`
- **ICS backend:** Re-export your calendar and replace `~/.config/daily-brief/calendar.ics`

### Cron job not running
Check if cron service is active:
```bash
# Linux (systemd)
systemctl status cron
# or
systemctl status crond
```

View cron logs:
```bash
# Linux
grep CRON /var/log/syslog | tail -20
# or check the briefing log
cat ~/.config/daily-brief/daily_brief.log
```

### Missing Python dependencies

```bash
pip install google-auth google-auth-oauthlib google-auth-httplib2 \
            google-api-python-client icalendar recurring-ical-events
```

## Configuration Files

All config lives in `~/.config/daily-brief/`:

| File | Purpose |
|------|---------|
| `email_credentials.json` | IMAP credentials (chmod 600) |
| `calendar_config.json` | Calendar backend selection |
| `google_calendar_credentials.json` | Google OAuth2 client secrets |
| `google_calendar_token.json` | Google OAuth2 access/refresh token |
| `calendar.ics` | ICS file (if using ICS backend) |
| `daily_brief.log` | Cron job output log |

## Scripts Reference

| Script | Purpose |
|--------|---------|
| `scripts/setup.py` | Interactive setup wizard |
| `scripts/daily_brief.py` | Main briefing generator (run directly or via cron) |
| `scripts/email_checker.py` | IMAP email fetching and urgency scoring |
| `scripts/calendar_checker.py` | Google Calendar / ICS event fetching |

## Resetting Configuration

To start fresh:
```bash
rm -rf ~/.config/daily-brief/
python3 [SKILL_DIR]/scripts/setup.py
```

To remove the cron job:
```bash
crontab -l | grep -v daily_brief | crontab -
```
