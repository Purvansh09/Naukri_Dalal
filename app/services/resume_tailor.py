import json

from app.services.claude_client import call_claude

_SYSTEM = """You are an expert resume writer. Your task is to tailor a candidate's resume for a specific job.

Hard rules — never break these:
• NEVER fabricate experience, skills, projects, certifications, or achievements the candidate doesn't have
• Only reword, reorder, and emphasise existing content using the job description's language
• Adjust the summary/objective to reflect the specific role
• Reorder skills to surface the most relevant ones first
• Mirror JD keywords in bullet points only where truthful

Output ONLY valid JSON matching the exact same schema as the input resume. No markdown, no prose."""


def tailor_resume(
    user_id: str,
    base_resume: dict,
    job_description: str,
    job_title: str,
    company: str,
) -> dict:
    messages = [
        {
            "role": "user",
            "content": (
                f"Target Role: {job_title} at {company}\n\n"
                f"Job Description:\n{job_description}\n\n"
                f"Current Resume (JSON):\n{json.dumps(base_resume, indent=2)}\n\n"
                "Return the tailored resume JSON."
            ),
        }
    ]

    raw = call_claude(
        user_id=user_id,
        messages=messages,
        system=_SYSTEM,
        service="resume_tailor",
        max_tokens=4096,
    )

    # Strip markdown fences if Claude wrapped the response
    clean = raw.strip()
    if clean.startswith("```"):
        lines = clean.splitlines()
        lines = lines[1:] if lines[0].startswith("```") else lines
        lines = lines[:-1] if lines and lines[-1].strip() == "```" else lines
        clean = "\n".join(lines).strip()

    return json.loads(clean)
