# 00 — Remediation Baseline

Date: 2026-12-17. Scope: full repository remediation per MASTER REPOSITORY
REMEDIATION PROMPT (10 stages). All findings below were verified against
source code, not audit documents.

## Starting state (verified)

- Git: `main` @ `7266eba`, clean tree before remediation began.
- Backend tests: 56 passing (SQLite), ML tests: 6 passing.
- External review (ChatGPT) confirmed: ML runtime deps missing from
  production requirements (startup crash, not degraded service), NaN in
  prediction-history JSON breaks PostgreSQL JSONB, disease history mislabeled
  `pest`, farm `total_area` accepts NaN/Infinity, MQTT listener started per
  Gunicorn worker at import, backbone weights downloaded at inference,
  Vercel/AWS deployment leftovers, missing CI, hardcoded dashboard values.

## Deployment target decision

Render (`render.yaml` + managed Postgres) is the single authoritative target,
per the owner-approved audit roadmap (docs/audit/08, 10). Vercel
(`api/index.py`, `vercel.json`) and AWS (`.github/workflows/deploy.yml`)
were removed as obsolete — they conflicted with the Alembic-only rule and
the Render-only decision. `docker-compose.yml` is retained for local
all-in-one development only, not as a production target.

## Verification environment

- Local dev venv: `venv_agro` (Python 3.9) — existing test env.
- Clean inference verification venv: `/tmp/agro_infer_venv`
  (Python 3.11, `requirements.txt` + `requirements-inference.txt` only).
