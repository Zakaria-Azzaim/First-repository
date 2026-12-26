import json
import os
from openai import OpenAI
from db import get_jobs_by_status, update_job_match

SYSTEM_PROMPT = """
You are a strict technical recruiter assistant. Compare the candidate's CV against the job description.
Return ONLY valid JSON with these exact keys:
{
  "score": <integer 0-100>,
  "reason": "<1 short sentence explaining fit or dealbreakers>",
  "cover_note": "<3-sentence tailored application pitch using ONLY real facts/skills from the CV. Never invent experience.>"
}
"""

def main():
    with open("config.json", "r", encoding="utf-8") as f:
        cfg = json.load(f)
    with open("master_cv.txt", "r", encoding="utf-8") as f:
        cv_text = f.read().strip()

    api_key = os.environ.get("LLM_API_KEY")
    if not api_key:
        raise RuntimeError("Missing LLM_API_KEY environment variable")

    client = OpenAI(
        api_key=api_key,
        base_url=cfg["llm_base_url"]
    )

    new_jobs = get_jobs_by_status("NEW")
    min_score = cfg.get("min_score", 75)

    for job in new_jobs:
        user_msg = (
            f"CANDIDATE CV:\n{cv_text[:4000]}\n\n"
            f"JOB TITLE: {job['title']}\n"
            f"COMPANY: {job['company']}\n"
            f"LOCATION: {job['location']}\n"
            f"DESCRIPTION:\n{job['description']}"
        )
        try:
            resp = client.chat.completions.create(
                model=cfg["llm_model"],
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_msg}
                ],
                temperature=0.2,
                response_format={"type": "json_object"}
            )
            data = json.loads(resp.choices[0].message.content)
            score = int(data.get("score", 0))
            reason = str(data.get("reason", ""))
            note = str(data.get("cover_note", ""))
            status = "APPROVED_FOR_REVIEW" if score >= min_score else "REJECTED"
            update_job_match(job["id"], score, reason, note, status)
            print(f"[{score}] {job['company']} - {job['title']} -> {status}")
        except Exception as e:
            print(f"Error scoring job {job['id']}: {e}")

if __name__ == "__main__":
    main()
