"""
PDF resume parser.
Extracts raw text from a PDF, then asks Claude to structure it
into a clean JSON resume object.
"""

import json
import pdfplumber
from io import BytesIO

from app.services.claude_client import call_claude

_SYSTEM = """You are a resume parser. Extract all information from the resume text and return a structured JSON object with exactly these keys:

{
  "full_name": "",
  "email": "",
  "phone": "",
  "location": "",
  "summary": "",
  "skills": [],
  "experience": [
    {
      "company": "",
      "role": "",
      "duration": "",
      "location": "",
      "bullets": []
    }
  ],
  "education": [
    {
      "institution": "",
      "degree": "",
      "year": "",
      "grade": ""
    }
  ],
  "projects": [
    {
      "name": "",
      "description": "",
      "tech": [],
      "link": ""
    }
  ],
  "certifications": [],
  "links": {
    "linkedin": "",
    "github": "",
    "portfolio": ""
  }
}

Rules:
- Extract exactly what is written — never invent or assume anything
- If a field is not present, use empty string "" or empty list []
- Output ONLY valid JSON, no markdown fences, no prose
"""


def extract_text_from_pdf(pdf_bytes: bytes) -> str:
    text_parts = []
    with pdfplumber.open(BytesIO(pdf_bytes)) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                text_parts.append(text)
    return "\n".join(text_parts)


def parse_resume_pdf(user_id: str, pdf_bytes: bytes) -> dict:
    raw_text = extract_text_from_pdf(pdf_bytes)

    if not raw_text.strip():
        raise ValueError("Could not extract text from PDF. Make sure it is not a scanned image.")

    messages = [
        {
            "role": "user",
            "content": f"Parse this resume into structured JSON:\n\n{raw_text}",
        }
    ]

    response = call_claude(
        user_id=user_id,
        messages=messages,
        system=_SYSTEM,
        service="pdf_parser",
        max_tokens=2048,
    )

    return _safe_parse_json(response)


def _safe_parse_json(text: str) -> dict:
    """Parse JSON from Claude response, stripping markdown fences if present."""
    text = text.strip()

    # Strip ```json ... ``` or ``` ... ``` fences
    if text.startswith("```"):
        lines = text.splitlines()
        # Remove first line (```json or ```) and last line (```)
        lines = lines[1:] if lines[0].startswith("```") else lines
        lines = lines[:-1] if lines and lines[-1].strip() == "```" else lines
        text = "\n".join(lines).strip()

    return json.loads(text)
