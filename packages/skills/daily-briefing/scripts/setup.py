#!/usr/bin/env python3
"""
Daily Briefing Setup Wizard
Run this once to configure email credentials, calendar access, and the 8am cron job.

Usage:
    python3 scripts/setup.py
"""

import json
import os
import subprocess
import sys
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "daily-brief"
EMAIL_CREDS_FILE = CONFIG_DIR / "email_credentials.json"
CALENDAR_CONFIG_FILE = CONFIG_DIR / "calendar_config.json"
GCAL_CREDS_FILE = CONFIG_DIR / "google_calendar_credentials.json"
ICS_FILE = CONFIG_DIR / "calendar.ics"

SCRIPT_DIR = Path(__file__).parent
BRIEF_SCRIPT = SCRIPT_DIR / "daily_brief.py"


IMAP_PRESETS = {
    "1": {"name": "Gmail",   "imap_host": "imap.gmail.com",   "imap_port": 993},
    "2": {"name": "Outlook", "imap_host": "outlook.office365.com", "imap_port": 993},
    "3": {"name": "Yahoo",   "imap_host": "imap.mail.yahoo.com",   "imap_port": 993},
    "4": {"name": "iCloud",  "imap_host": "imap.mail.me.com",       "imap_port": 993},
    "5": {"name": "Custom",  "imap_host": None,                     "imap_port": 993},
}


def print_banner():
    print("\n" + "=" * 58)
    print("   Daily Briefing Setup Wizard")
    print("=" * 58)
    print("This wizard will help you configure:")
    print("  1. Email access (IMAP)")
    print("  2. Calendar access (Google Calendar or ICS file)")
    print("  3. Automatic 8am daily cron job")
    print("=" * 58 + "\n")


def prompt(text, default=None, secret=False):
    if default:
        text = f"{text} [{default}]"
    text += ": "
    if secret:
        import getpass
        value = getpass.getpass(text).strip()
    else:
        value = input(text).strip()
    return value or default or ""


def setup_email():
    print("\n--- Email Setup (IMAP) ---\n")
    print("Select your email provider:")
    for k, v in IMAP_PRESETS.items():
        print(f"  {k}. {v['name']}")
    print("  6. Skip email setup\n")

    choice = prompt("Enter choice", default="1")
    if choice == "6":
        print("⏭  Skipping email setup.")
        return False

    preset = IMAP_PRESETS.get(choice, IMAP_PRESETS["1"])
    imap_host = preset["imap_host"]
    imap_port = preset["imap_port"]

    if choice == "5" or imap_host is None:
        imap_host = prompt("IMAP server hostname (e.g. imap.example.com)")
        imap_port = int(prompt("IMAP port", default="993"))

    print(f"\nConnecting to {imap_host}:{imap_port}")

    if preset["name"] == "Gmail":
        print("\n⚠️  Gmail requires an App Password (not your regular password).")
        print("   To generate one:")
        print("   1. Go to https://myaccount.google.com/security")
        print("   2. Enable 2-Step Verification if not already enabled")
        print("   3. Go to 'App passwords' → create one for 'Mail'")
        print("   4. Use the 16-character password below\n")

    username = prompt("Email address / username")
    password = prompt("Password (App Password for Gmail)", secret=True)
    folder = prompt("IMAP folder to check", default="INBOX")

    creds = {
        "provider": preset["name"].lower(),
        "imap_host": imap_host,
        "imap_port": imap_port,
        "username": username,
        "password": password,
        "folder": folder,
    }

    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(EMAIL_CREDS_FILE, "w") as f:
        json.dump(creds, f, indent=2)
    os.chmod(EMAIL_CREDS_FILE, 0o600)

    print(f"\n✅ Email credentials saved to {EMAIL_CREDS_FILE}")
    print("   Testing connection…")

    try:
        import imaplib
        mail = imaplib.IMAP4_SSL(imap_host, imap_port)
        mail.login(username, password)
        mail.logout()
        print("   ✅ Connection successful!")
        return True
    except Exception as e:
        print(f"   ❌ Connection failed: {e}")
        print("   Check your credentials and try again.")
        return False


def setup_calendar():
    print("\n--- Calendar Setup ---\n")
    print("Select calendar backend:")
    print("  1. Google Calendar API (recommended)")
    print("  2. ICS / iCal file (manual export from any calendar app)")
    print("  3. Skip calendar setup\n")

    choice = prompt("Enter choice", default="1")

    if choice == "3":
        print("⏭  Skipping calendar setup.")
        return False

    backend = "google" if choice == "1" else "ics"

    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(CALENDAR_CONFIG_FILE, "w") as f:
        json.dump({"backend": backend}, f, indent=2)

    if backend == "google":
        _setup_google_calendar()
    else:
        _setup_ics_calendar()

    return True


def _setup_google_calendar():
    print("\n--- Google Calendar API Setup ---\n")
    print("You need OAuth2 credentials from Google Cloud Console.")
    print("Steps:")
    print("  1. Go to https://console.cloud.google.com/")
    print("  2. Create a project (or select an existing one)")
    print("  3. Enable the 'Google Calendar API'")
    print("  4. Go to 'Credentials' → 'Create Credentials' → 'OAuth client ID'")
    print("  5. Application type: 'Desktop app'")
    print("  6. Download the JSON file\n")

    creds_path = prompt(f"Path to downloaded credentials JSON file")
    if not creds_path:
        print("⏭  Skipping — you can add credentials later at:")
        print(f"   {GCAL_CREDS_FILE}")
        return

    src = Path(creds_path).expanduser()
    if not src.exists():
        print(f"❌ File not found: {src}")
        return

    import shutil
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy(src, GCAL_CREDS_FILE)
    os.chmod(GCAL_CREDS_FILE, 0o600)
    print(f"✅ Credentials copied to {GCAL_CREDS_FILE}")

    print("\nRunning OAuth2 authorization flow (a browser window will open)…")
    try:
        from calendar_checker import _get_gcal_service
        _get_gcal_service()
        print("✅ Google Calendar authorized successfully!")
    except ImportError:
        print("⚠️  Google libraries not installed yet.")
        print("   Run: pip install google-auth google-auth-oauthlib google-api-python-client")
        print("   Then re-run this setup to authorize.")
    except Exception as e:
        print(f"❌ Authorization failed: {e}")


def _setup_ics_calendar():
    print("\n--- ICS Calendar Setup ---\n")
    print("Export your calendar as an ICS file:")
    print("  • Google Calendar: Settings → Export → Download .ics")
    print("  • Apple Calendar: File → Export → Calendar Archive")
    print("  • Outlook: File → Open & Export → Import/Export → Export to ICS\n")
    print(f"Place the exported .ics file at:\n  {ICS_FILE}\n")
    print("⚠️  Note: ICS files are static snapshots. Re-export periodically for fresh data.")
    print("   For live calendar data, use the Google Calendar API option instead.\n")

    ics_path = prompt("Path to your .ics file (or press Enter to set up manually later)")
    if ics_path:
        src = Path(ics_path).expanduser()
        if src.exists():
            import shutil
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            shutil.copy(src, ICS_FILE)
            print(f"✅ ICS file copied to {ICS_FILE}")
        else:
            print(f"❌ File not found: {src}")


def setup_cron():
    print("\n--- Cron Job Setup (Daily 8:00 AM) ---\n")
    print("This will add a cron job to run the daily briefing every morning at 8am.")

    confirm = prompt("Set up automatic 8am cron job? (y/n)", default="y")
    if confirm.lower() != "y":
        print("⏭  Skipping cron job setup.")
        _print_manual_cron_instructions()
        return

    python = sys.executable
    script = str(BRIEF_SCRIPT.resolve())
    log_file = str(Path.home() / ".config" / "daily-brief" / "daily_brief.log")

    cron_line = f"0 8 * * * {python} {script} >> {log_file} 2>&1"

    try:
        # Read existing crontab
        result = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
        existing = result.stdout if result.returncode == 0 else ""

        if cron_line in existing:
            print("✅ Cron job already exists — nothing to change.")
            return

        # Remove any old daily-briefing cron lines
        lines = [l for l in existing.splitlines() if "daily_brief.py" not in l]
        lines.append(cron_line)
        new_crontab = "\n".join(lines) + "\n"

        proc = subprocess.run(["crontab", "-"], input=new_crontab, text=True, capture_output=True)
        if proc.returncode == 0:
            print(f"✅ Cron job installed: {cron_line}")
            print(f"   Logs will be written to: {log_file}")
        else:
            print(f"❌ Failed to install cron job: {proc.stderr}")
            _print_manual_cron_instructions(cron_line)
    except FileNotFoundError:
        print("❌ 'crontab' command not found.")
        _print_manual_cron_instructions(cron_line)


def _print_manual_cron_instructions(cron_line=None):
    python = sys.executable
    script = str(BRIEF_SCRIPT.resolve())
    log = str(Path.home() / ".config" / "daily-brief" / "daily_brief.log")
    line = cron_line or f"0 8 * * * {python} {script} >> {log} 2>&1"
    print("\nTo set up the cron job manually, run:")
    print("    crontab -e")
    print("Then add this line:")
    print(f"    {line}\n")


def install_dependencies():
    print("\n--- Installing Python Dependencies ---\n")
    deps = [
        "google-auth",
        "google-auth-oauthlib",
        "google-auth-httplib2",
        "google-api-python-client",
        "icalendar",
        "recurring-ical-events",
    ]
    confirm = prompt(f"Install optional dependencies via pip? (y/n)", default="y")
    if confirm.lower() != "y":
        print("⏭  Skipping dependency installation.")
        print(f"   Install manually: pip install {' '.join(deps)}")
        return
    subprocess.run([sys.executable, "-m", "pip", "install", "--quiet"] + deps)
    print("✅ Dependencies installed.")


def run_test():
    print("\n--- Test Run ---\n")
    confirm = prompt("Run a test dry-run now (prints to terminal, no file saved)? (y/n)", default="y")
    if confirm.lower() != "y":
        return
    print("\nRunning daily_brief.py --dry-run …\n" + "-" * 40)
    subprocess.run([sys.executable, str(BRIEF_SCRIPT), "--dry-run"])


def main():
    print_banner()
    install_dependencies()
    setup_email()
    setup_calendar()
    setup_cron()
    run_test()
    print("\n" + "=" * 58)
    print("   Setup complete! Your daily brief will run at 8am.")
    print("   To test manually:")
    print(f"   python3 {BRIEF_SCRIPT}")
    print("=" * 58 + "\n")


if __name__ == "__main__":
    main()
