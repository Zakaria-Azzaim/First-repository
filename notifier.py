import html
import os
import requests
from db import get_jobs_by_status, update_job_status

def send_telegram(token: str, chat_id: str, text: str):
    url = f"https://telegram.org{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }
    res = requests.post(url, json=payload, timeout=15)
    res.raise_for_status()

def main():
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        raise RuntimeError("Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID")

    approved = get_jobs_by_status("APPROVED_FOR_REVIEW")
    for job in approved:
        msg = (
            f"🔥 <b>Match {job['score']}/100</b> — <b>{html.escape(job['company'].upper())}</b>\n"
            f"📌 {html.escape(job['title'])}\n"
            f"🌍 {html.escape(job['location'] or 'Remote')}\n"
            f"💡 <i>{html.escape(job['reason'])}</i>\n\n"
            f"🔗 <a href=\"{html.escape(job['canonical_url'])}\">Apply Directly</a>\n\n"
            f"📋 <b>Tap to copy cover note:</b>\n"
            f"<pre>{html.escape(job['tailored_note'])}</pre>"
        )
        try:
            send_telegram(token, chat_id, msg)
            update_job_status(job["id"], "NOTIFIED")
            print(f"Sent alert for {job['company']} - {job['title']}")
        except Exception as e:
            print(f"Telegram failed for job {job['id']}: {e}")

if __name__ == "__main__":
    main()
