# 08 — Corrected Master Roadmap

**Audit date:** 2026-12-17 · Supersedes remaining work in `MASTER_AIML_REBUILD_PLAN.md` (whose Phases 0–6-equivalent are done: datasets, models, backend, weather/IoT, Postgres). This roadmap finishes the **product**.

Guiding rule (unchanged): no fabricated data, honest labels, docs match code, IoT optional.

---

## Track A — Core Product (farmer experience)

### A1 — Commit baseline & register flow
- **Objective:** make the current state real, reviewable, deployable-ish.
- **Features:** commit all Phase 3–6 work; add `/register` page (or modal) posting to `/api/auth/register`; fix login.html dead link; add logout + token-expiry handling.
- **Deps:** owner approval of this roadmap.
- **Status:** register API done; UI missing.
- **Remaining:** register UI, logout, commit.
- **Acceptance:** new user can register→login→see dashboard; `git status` clean.
- **Tests:** e2e smoke (manual checklist ok for now); existing auth tests stay green.
- **Deliverables:** committed tree, register page.

### A2 — Farm & crop management UI
- **Objective:** farmers manage their land.
- **Features:** farms list/create/edit/delete UI; farm selector persisted (localStorage or `/api/auth/me`-scoped); crop add/list/status UI; wire farm context into dashboard.
- **Deps:** A1.
- **Status:** API complete (`api/farms.py`), zero UI.
- **Remaining:** all UI; optional schema adds (lat/lon, area_unit, season, expected/actual yield — needs migration).
- **Acceptance:** farmer creates 2 farms, adds crops, switches farm, sees farm-scoped data.
- **Tests:** extend `test_backend_api.py` for new fields; manual UI checklist.
- **Deliverables:** farms/crops views in dashboard.

### A3 — History & account
- **Objective:** review past predictions; manage account.
- **Features:** history view (type filter, pagination beyond limit-200); profile page (name, password change — needs endpoint); delete-account decision.
- **Deps:** A1.
- **Acceptance:** user sees own yield+disease history; can change password.
- **Tests:** history filter tests; password-change tests.
- **Deliverables:** history + account views, `PATCH /api/auth/password`.

---

## Track B — AI/ML completion

### B1 — Yield prediction productization
- **Objective:** connect model to farm reality.
- **Features:** pass `farm_id`/crop context into predict (store linkage in history); farm-level vs state-level decision (see D-register); optional SHAP/top-feature explanation; resolve or further caveat yield units.
- **Deps:** A2 (farm entities), owner decision on scope.
- **Status:** model + API real; state-level only; no explanation.
- **Acceptance:** prediction response links to farm/crop record; explanation or documented deferral.
- **Tests:** linkage persistence test; contract unchanged otherwise.
- **Deliverables:** updated `ml.py`, history schema field, UI note.

### B2 — Disease productization
- **Objective:** trustworthy diagnosis experience.
- **Features:** verified disease information/treatment content (curated, sourced — replaces deleted placeholder dict); relabel history `prediction_type` "pest"→"disease" (migration or mapping); optional Grad-CAM; acquire real-field validation set (owner task) and report field accuracy honestly.
- **Deps:** none for content; field set is external.
- **Status:** model+API real; no advice content; lab-domain only.
- **Acceptance:** every disease class has sourced info or explicit "info pending"; field-eval report if set obtained.
- **Tests:** content-coverage test; inference contract stable.
- **Deliverables:** disease info module + UI panel.

### B3 — Model lifecycle (minimal honest version)
- **Objective:** replace JSON registry + dead `mlops.py` with something real but small.
- **Features:** DB `model_versions` table + migration; `/api/models` read endpoint; delete or rewrite `mlops.py`; optional Prometheus `agro_predictions_total`/`latency` counters (real, cheap); document MLflow as dev-only or drop.
- **Deps:** none.
- **Status:** JSON registry exists; no DB registry; mock file dead.
- **Acceptance:** model version queryable via API; no mock code remains; `/metrics` shows `agro_*` if implemented.
- **Tests:** registry endpoint test; metrics presence check.
- **Deliverables:** migration, endpoint, cleanup.

---

## Track C — Backend & Data

### C1 — Weather persistence & ag-linkage
- **Objective:** weather becomes agricultural intelligence, not just an API.
- **Features:** `weather_observations` table (provider, kind, observed_at, values, is_fallback) per plan §3.C; persist current-reads; `GET /api/weather/history`; feed location into yield context; Open-Meteo fallback (optional).
- **Deps:** A2 (farm location), B1 optional.
- **Status:** live API only, cache-only, no DB.
- **Acceptance:** observations persisted with provenance; history endpoint returns real rows.
- **Tests:** persistence + history tests; failure-path tests exist.
- **Deliverables:** migration, service changes, endpoints.

### C2 — Recommendations (scope TBD — see D2)
- **Objective:** close the advice loop.
- **Features:** rule-based v1: disease→treatment info (B2), weather→simple agronomic notes (e.g., heavy-rain forecast + standing crop), yield→plain-language caveats. Explicitly labelled "guidance, not agronomic advice."
- **Deps:** B2 content, C1 weather.
- **Status:** missing.
- **Acceptance:** dashboard shows recommendation cards sourced from real data; no hardcoded filler.
- **Tests:** rule unit tests.
- **Deliverables:** `services/recommendation_service.py`, UI section.

### C3 — Backend hardening leftovers
- **Objective:** finish security/stability backlog.
- **Features:** HTTPS (platform-level), shared rate-limit store or documented single-worker constraint, token revocation/refresh decision, audit log for auth+predictions, remove `mlops.py` mock, consolidate 3 rate-limit implementations, fix `/tmp` vs `instance` SQLite ambiguity, add `/ready` endpoint.
- **Deps:** deployment target confirmed.
- **Acceptance:** report-50 checklist items closed or explicitly waived.
- **Deliverables:** security sign-off doc.

---

## Track D — Frontend

### D1 — Dashboard truthfulness pass
- **Objective:** every widget real or labelled demo.
- **Features:** replace hardcoded user/weather/stats/chart with API data or remove; farm selector; loading/empty/error states; rename "Pest Analysis"→"Crop Health"; remove dead inputs (district/area) or wire them; add logout.
- **Deps:** A2, C1.
- **Acceptance:** no `Math.random()`/hardcoded values in data paths; report-31 honest-label rules hold.
- **Tests:** manual QA checklist + optional Playwright smoke.
- **Deliverables:** updated `dashboard.html` (+ split JS if it grows).

### D2 — New views
- **Objective:** complete farmer workflows in UI.
- **Features:** register page, farms/crops management views, history view, account view, sensor registration view (optional track), weather forecast card.
- **Deps:** A1–A3, C1.
- **Acceptance:** all journeys in report 04 step-by-step work in browser.
- **Deliverables:** new templates/sections.

---

## Track E — Quality & Release

### E1 — CI pipeline
- **Objective:** tests run on every push.
- **Features:** `.github/workflows/ci.yml`: ruff lint, `pytest backend/tests` (fresh SQLite per run), `pytest ml/tests` (CPU-feasible subset), `alembic upgrade head` smoke, docker build. Delete or fix `deploy.yml`.
- **Deps:** none.
- **Acceptance:** green CI on main.

### E2 — Deployment (single target)
- **Objective:** one live environment serving real predictions.
- **Features:** commit everything; Render `requirements.txt` += `requirements-local.txt` ML subset (or slim CPU pins); artifact delivery (image-bake per owner decision #4 — verify size fits); `flask db upgrade` already in build; env vars documented; `/health`+`/ready`; HTTPS via Render; remove `api/`+`vercel.json`; fix or delete compose prometheus/nginx defects; DB backup procedure documented.
- **Deps:** A1 (commit), C3, E1.
- **Acceptance:** production URL returns real yield+disease predictions; health truthful.
- **Deliverables:** live deploy + runbook.

### E3 — Docs honesty pass
- **Objective:** docs match code.
- **Features:** rewrite README (correct port, real features, remove i18n claim unless built), mark/rewrite `Project_Report.md`, `SaaS_Architecture.md`, `ULTIMATE_PROJECT_REPORT.md`, `MLOps_Monitoring_Guide.md`, `PROJECT_STRUCTURE.md`; keep audit trail in `docs/audit/` + `datasets/reports/`.
- **Deps:** E2 (final truth).
- **Acceptance:** line-by-line docs audit; no unverifiable claims.

---

## Optional Track F — IoT

- **F1:** update `main.ino` to new contract (`agro/sensors/<device_id>` + token + message_id + real sensors, drop hardcoded humidity/pH) — or formally mark firmware demo-only.
- **F2:** mosquitto service in compose; TLS+ACLs before any remote deployment (report 48).
- **F3:** sensor registration UI (part of D2 optional).
- **Gate:** none of F blocks Tracks A–E.

---

## Suggested execution order

```
A1 → (A2 ∥ A3 ∥ B3 ∥ C1 ∥ D1) → B1 ∥ B2 ∥ C2 → D2 → C3 → E1 → E2 → E3
                                              └→ F anytime after A2
```

**Immediate next action:** owner approves roadmap → A1 (commit + register flow) starts Track A.
