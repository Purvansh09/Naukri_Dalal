import json

from app.models.application import ScoreResult
from app.services.claude_client import call_claude

_SYSTEM = """You are a career advisor analyzing job-candidate fit.
Given a job description and candidate profile, output a JSON object with exactly these keys:
  "score"          — integer 0-100, overall relevance
  "reasons"        — list of 3-5 strings explaining the score
  "missing_skills" — list of skills the JD requires but the candidate lacks

Be honest and strict. Output ONLY valid JSON — no markdown fences, no prose."""


def score_job(user_id: str, job_description: str, user_profile: dict) -> ScoreResult:
    messages = [
        {
            "role": "user",
            "content": (
                f"Job Description:\n{job_description}\n\n"
                f"Candidate Profile:\n{json.dumps(user_profile, indent=2)}\n\n"
                "Analyze the fit and output the JSON."
            ),
        }
    ]

    raw = call_claude(
        user_id=user_id,
        messages=messages,
        system=_SYSTEM,
        service="scoring",
        max_tokens=512,
    )

    # Strip markdown fences if Claude wrapped the response
    clean = raw.strip()
    if clean.startswith("```"):
        lines = clean.splitlines()
        lines = lines[1:] if lines[0].startswith("```") else lines
        lines = lines[:-1] if lines and lines[-1].strip() == "```" else lines
        clean = "\n".join(lines).strip()

    data = json.loads(clean)
    return ScoreResult(
        score=int(data["score"]),
        reasons=data.get("reasons", []),
        missing_skills=data.get("missing_skills", []),
    )
