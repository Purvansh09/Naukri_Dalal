# JobAgent API

Multi-tenant FastAPI + Supabase backend for an AI-powered job application agent. Scrapes LinkedIn postings, scores each against the user's resume with Claude, tailors the resume to matching roles, submits applications, and schedules follow-up emails — all under a per-user token budget.

> **Status: working prototype.** Auth, the token-budget system, PDF resume parsing, relevance scoring, resume tailoring, and the auto-apply decision pipeline are built and tested end to end. Google Sheets logging, Gmail follow-up delivery, and Razorpay billing are scaffolded but not yet wired up.

## Stack

| Layer | Tech |
|---|---|
| API | FastAPI 0.115 |
| Auth | Supabase Auth (JWT + Google OAuth) |
| DB | Supabase (Postgres) with RLS |
| AI | Claude claude-sonnet-4-6 via Anthropic SDK |
| Scraping | Apify LinkedIn Jobs Scraper |
| Email | Gmail API (OAuth per user) |
| Sheets | Google Sheets API |
| Payments | Razorpay |
| Scheduler | APScheduler (daily 8 AM IST) |
| Deploy | Render |

## How it works

1. **Scrape** — Apify pulls LinkedIn listings matching the user's role/location/work-mode preferences, deduplicated against everything they've already applied to.
2. **Score** — each job description plus the user's parsed resume goes to Claude, which returns a 0–100 relevance score with reasons and skill gaps.
3. **Decide** — score ≥ threshold auto-applies; 55–74 queues for manual approval; below 55 is logged as skipped. Jobs with an external application URL are always flagged for manual handling.
4. **Tailor** — for auto-applied roles, Claude rewrites the resume summary, skills ordering, and bullet phrasing to mirror the job description's language. It is constrained never to invent experience the candidate doesn't have.
5. **Follow up** — a daily cron finds applications past their follow-up delay, drafts a short warm email with Claude, and sends it through the user's own Gmail account.

Every one of those Claude calls is metered against the user's monthly token allowance before it fires.

## Quick start

```bash
# 1. Clone and enter
cd jobagent

# 2. Create virtualenv
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure env
cp .env.example .env
# Fill in all values in .env

# 5. Apply Supabase schema
# Paste supabase/schema.sql into your project's SQL editor

# 6. Run locally
uvicorn app.main:app --reload
```

Docs at `http://localhost:8000/docs`.

## Token budget system

Every Claude API call goes through `app/services/claude_client.py`.

- Billing period resets on the user's `sub_start_date` anniversary (not calendar month)
- Estimation: `(total_chars / 4) * 1.3` before firing
- Actual `input_tokens + output_tokens` are logged to `usage_logs` after each call
- HTTP 429 is returned when projected usage would exceed the tier limit

| Tier | Monthly tokens | Price |
|---|---|---|
| starter | 100,000 | ₹299/mo |
| pro | 400,000 | ₹699/mo |
| power | 1,500,000 | ₹1,499/mo |

## Auto-apply logic

| Score | Action |
|---|---|
| ≥ threshold (default 75) | Tailor resume → apply via Easy Apply → log |
| 55–74 | Push to `borderline_approvals`, wait for user |
| < 55 | Log as skipped |
| Any score + `external_url` | Log as `manual_required`, save URL |

## Supabase setup

1. Create a new Supabase project
2. Enable Google OAuth provider under **Auth > Providers**
3. Run `supabase/schema.sql` in **SQL Editor**
4. Copy **Project URL** and **service_role key** into `.env`

## Render deployment

Push to GitHub and connect the repo on [render.com](https://render.com). The `render.yaml` configures the web service. Set all env vars marked `sync: false` in the Render dashboard.

## Key env vars

| Variable | Purpose |
|---|---|
| `ANTHROPIC_API_KEY` | Claude API |
| `SUPABASE_URL` | Supabase project URL |
| `SUPABASE_SERVICE_KEY` | Bypasses RLS — keep secret |
| `APIFY_API_TOKEN` | LinkedIn scraper |
| `GOOGLE_CLIENT_ID/SECRET` | Gmail + Sheets OAuth |
| `RAZORPAY_*` | Payment processing |
| `APP_URL` | Used for OAuth redirect URIs |

## Project structure

```
jobagent/
├── app/
│   ├── main.py               # FastAPI app, router registration, scheduler start
│   ├── config.py             # Pydantic Settings (reads .env)
│   ├── middleware/auth.py    # JWT dependency (get_current_user)
│   ├── models/               # Pydantic request/response models
│   ├── routers/              # One file per feature domain
│   └── services/
│       ├── claude_client.py  # ← ALL Claude calls go here
│       ├── apify_client.py   # LinkedIn scraper + dedup
│       ├── scoring.py        # JD ↔ profile relevance score
│       ├── resume_tailor.py  # Resume rewrite (never fabricates)
│       ├── gmail.py          # Send email as user
│       ├── sheets.py         # Append/update Google Sheet rows
│       └── scheduler.py      # APScheduler daily follow-up cron
├── supabase/schema.sql       # Full schema + RLS policies
├── requirements.txt
├── render.yaml
└── .env.example
```
