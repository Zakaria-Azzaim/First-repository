import json
import re
from datetime import datetime, timedelta, timezone
from bs4 import BeautifulSoup
import requests
from db import init_db, insert_job_if_new

def clean_html(raw_html: str) -> str:
    if not raw_html:
        return ""
    text = BeautifulSoup(raw_html, "html.parser").get_text(separator=" ")
    text = re.sub(r"\s+", " ", text).strip()
    return text[:1500]

def is_fresh(dt_str_or_ms, max_age_hours: int) -> bool:
    if not dt_str_or_ms:
        return True
    cutoff = datetime.now(timezone.utc) - timedelta(hours=max_age_hours)
    try:
        if isinstance(dt_str_or_ms, (int, float)):
            dt = datetime.fromtimestamp(dt_str_or_ms / 1000.0, tz=timezone.utc)
        else:
            dt = datetime.fromisoformat(str(dt_str_or_ms).replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
        return dt >= cutoff
    except Exception:
        return True

def passes_filters(title: str, location: str, desc: str, cfg: dict) -> bool:
    t_low = title.lower()
    full_low = f"{title} {location} {desc}".lower()

    for bad in cfg.get("exclude_keywords", []):
        if bad.lower() in full_low:
            return False

    role_kws = [k.lower() for k in cfg.get("role_keywords", [])]
    if role_kws and not any(k in t_low for k in role_kws):
        return False

    niche_kws = [k.lower() for k in cfg.get("niche_keywords", [])]
    if niche_kws and not any(k in full_low for k in niche_kws):
        return False

    return True

def fetch_greenhouse(slug: str) -> list[dict]:
    url = f"https://greenhouse.io{slug}/jobs?content=true"
    res = requests.get(url, timeout=15)
    if res.status_code != 200:
        return []
    jobs = []
    for item in res.json().get("jobs", []):
        jobs.append({
            "company": slug,
            "title": item.get("title", ""),
            "location": (item.get("location") or {}).get("name", ""),
            "canonical_url": item.get("absolute_url", ""),
            "description": clean_html(item.get("content", "")),
            "posted_at": item.get("updated_at")
        })
    return jobs

def fetch_lever(slug: str) -> list[dict]:
    url = f"https://lever.co{slug}?mode=json"
    res = requests.get(url, timeout=15)
    if res.status_code != 200:
        return []
    jobs = []
    for item in res.json():
        cats = item.get("categories") or {}
        jobs.append({
            "company": slug,
            "title": item.get("text", ""),
            "location": cats.get("location", ""),
            "canonical_url": item.get("hostedUrl", ""),
            "description": clean_html(item.get("descriptionPlain", "") or item.get("description", "")),
            "posted_at": item.get("createdAt")
        })
    return jobs

def fetch_ashby(slug: str) -> list[dict]:
    url = f"https://ashbyhq.com{slug}"
    res = requests.get(url, timeout=15)
    if res.status_code != 200:
        return []
    jobs = []
    for item in res.json().get("jobs", []):
        jobs.append({
            "company": slug,
            "title": item.get("title", ""),
            "location": item.get("location", ""),
            "canonical_url": item.get("jobUrl", ""),
            "description": clean_html(item.get("descriptionPlain", "") or item.get("descriptionHtml", "")),
            "posted_at": item.get("publishedAt")
        })
    return jobs

def main():
    init_db()
    with open("config.json", "r", encoding="utf-8") as f:
        cfg = json.load(f)

    max_age = cfg.get("max_age_hours", 36)
    candidates = []

    for slug in cfg.get("greenhouse_boards", []):
        candidates.extend(fetch_greenhouse(slug))
    for slug in cfg.get("lever_boards", []):
        candidates.extend(fetch_lever(slug))
    for slug in cfg.get("ashby_boards", []):
        candidates.extend(fetch_ashby(slug))

    added = 0
    for job in candidates:
        if not is_fresh(job.get("posted_at"), max_age):
            continue
        if not passes_filters(job["title"], job["location"], job["description"], cfg):
            continue
        if insert_job_if_new(job):
            added += 1

    print(f"Scraped {len(candidates)} total | Saved {added} new niche jobs.")

if __name__ == "__main__":
    main()
