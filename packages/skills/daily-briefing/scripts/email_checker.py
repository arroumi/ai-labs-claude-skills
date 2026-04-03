"""
Email checker module for daily-briefing skill.
Connects via IMAP to fetch unread emails from the last 24 hours.
Supports Gmail, Outlook, Yahoo, and any IMAP-compatible provider.
"""

import imaplib
import email
import json
import os
import re
from datetime import datetime, timedelta, timezone
from email.header import decode_header
from email.utils import parsedate_to_datetime
from pathlib import Path


CONFIG_DIR = Path.home() / ".config" / "daily-brief"
CREDENTIALS_FILE = CONFIG_DIR / "email_credentials.json"


URGENCY_KEYWORDS = [
    "urgent", "asap", "immediately", "action required", "action needed",
    "time sensitive", "time-sensitive", "deadline", "overdue", "past due",
    "critical", "emergency", "important", "priority", "respond by",
    "reply by", "by end of day", "by eod", "by cob", "today",
    "follow up", "follow-up", "awaiting your response", "please advise",
    "your attention", "requires your", "approval needed", "please review",
]

REPLY_KEYWORDS = [
    "please reply", "let me know", "can you", "could you", "would you",
    "thoughts?", "feedback?", "thoughts on", "what do you think",
    "are you available", "can we schedule", "quick question", "question for you",
    "confirm", "confirmation", "rsvp", "please confirm", "do you agree",
    "your input", "your thoughts", "your feedback", "get back to me",
]


def load_credentials():
    """Load email credentials from config file."""
    if not CREDENTIALS_FILE.exists():
        raise FileNotFoundError(
            f"Email credentials not found at {CREDENTIALS_FILE}.\n"
            "Run the setup script first: python3 scripts/setup.py"
        )
    with open(CREDENTIALS_FILE) as f:
        return json.load(f)


def decode_str(value):
    """Safely decode an email header value."""
    if value is None:
        return ""
    decoded_parts = decode_header(value)
    result = []
    for part, charset in decoded_parts:
        if isinstance(part, bytes):
            try:
                result.append(part.decode(charset or "utf-8", errors="replace"))
            except (LookupError, UnicodeDecodeError):
                result.append(part.decode("utf-8", errors="replace"))
        else:
            result.append(str(part))
    return " ".join(result).strip()


def get_email_body(msg):
    """Extract plain-text body from an email message."""
    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            disposition = str(part.get("Content-Disposition", ""))
            if content_type == "text/plain" and "attachment" not in disposition:
                try:
                    payload = part.get_payload(decode=True)
                    charset = part.get_content_charset() or "utf-8"
                    body = payload.decode(charset, errors="replace")
                    break
                except Exception:
                    pass
    else:
        try:
            payload = msg.get_payload(decode=True)
            charset = msg.get_content_charset() or "utf-8"
            if payload:
                body = payload.decode(charset, errors="replace")
        except Exception:
            pass
    return body[:2000]  # limit body preview


def score_urgency(subject, body, sender):
    """Return urgency score and reasons for flagging."""
    text = f"{subject} {body}".lower()
    sender_lower = sender.lower()

    urgent_hits = [kw for kw in URGENCY_KEYWORDS if kw in text]
    reply_hits = [kw for kw in REPLY_KEYWORDS if kw in text]

    is_urgent = len(urgent_hits) >= 1
    needs_reply = len(reply_hits) >= 1

    # Boost if subject alone contains urgency signals
    subject_lower = subject.lower()
    if any(kw in subject_lower for kw in URGENCY_KEYWORDS[:10]):
        is_urgent = True

    reasons = []
    if urgent_hits:
        reasons.append(f"urgent keywords: {', '.join(urgent_hits[:3])}")
    if reply_hits:
        reasons.append(f"reply requested: {', '.join(reply_hits[:2])}")

    return is_urgent, needs_reply, reasons


def fetch_unread_emails(hours_back=24):
    """
    Connect to IMAP server and fetch unread emails from the last N hours.
    Returns a list of dicts with email metadata and urgency info.
    """
    creds = load_credentials()
    provider = creds.get("provider", "imap")
    host = creds["imap_host"]
    port = int(creds.get("imap_port", 993))
    username = creds["username"]
    password = creds["password"]
    folder = creds.get("folder", "INBOX")

    since_dt = datetime.now(timezone.utc) - timedelta(hours=hours_back)
    since_str = since_dt.strftime("%d-%b-%Y")

    emails = []

    try:
        mail = imaplib.IMAP4_SSL(host, port)
        mail.login(username, password)
        mail.select(folder, readonly=True)

        # Search for unseen emails since yesterday
        status, message_ids = mail.search(None, f'(UNSEEN SINCE "{since_str}")')
        if status != "OK":
            return []

        ids = message_ids[0].split()
        # Process most recent first, cap at 50
        for msg_id in reversed(ids[-50:]):
            status, msg_data = mail.fetch(msg_id, "(RFC822)")
            if status != "OK":
                continue

            raw = msg_data[0][1]
            msg = email.message_from_bytes(raw)

            subject = decode_str(msg.get("Subject", "(no subject)"))
            sender = decode_str(msg.get("From", ""))
            date_str = msg.get("Date", "")

            try:
                msg_dt = parsedate_to_datetime(date_str)
                # Accept emails within our time window
                if msg_dt.tzinfo is None:
                    msg_dt = msg_dt.replace(tzinfo=timezone.utc)
                if msg_dt < since_dt:
                    continue
                received_at = msg_dt.strftime("%Y-%m-%d %H:%M %Z")
            except Exception:
                received_at = date_str

            body = get_email_body(msg)
            is_urgent, needs_reply, reasons = score_urgency(subject, body, sender)

            emails.append({
                "id": msg_id.decode(),
                "subject": subject,
                "sender": sender,
                "received_at": received_at,
                "body_preview": body[:300].replace("\n", " ").strip(),
                "is_urgent": is_urgent,
                "needs_reply": needs_reply,
                "flag_reasons": reasons,
            })

        mail.logout()
    except imaplib.IMAP4.error as e:
        raise ConnectionError(f"IMAP error: {e}")

    return emails


def get_flagged_emails(hours_back=24):
    """
    Fetch emails and return only those flagged as urgent or needing a reply,
    plus a summary of all unread emails.
    """
    all_emails = fetch_unread_emails(hours_back)
    flagged = [e for e in all_emails if e["is_urgent"] or e["needs_reply"]]
    unflagged_count = len(all_emails) - len(flagged)
    return {
        "total_unread": len(all_emails),
        "flagged": flagged,
        "other_unread_count": unflagged_count,
    }


if __name__ == "__main__":
    import sys
    hours = int(sys.argv[1]) if len(sys.argv) > 1 else 24
    result = get_flagged_emails(hours)
    print(json.dumps(result, indent=2, default=str))
