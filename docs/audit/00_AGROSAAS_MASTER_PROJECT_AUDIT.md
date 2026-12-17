# AgroSaaS — Master Project Audit

**Date:** 2026-12-17 · **Auditor:** Devin · **Scope:** complete repository, code-verified (prior handover claims were re-checked against source; tests were actually executed)
**Supporting reports:** [01 vision](01_original_product_vision.md) · [02 repo state](02_repository_current_state.md) · [03 traceability](03_requirement_traceability_matrix.md) · [04 user journey](04_farmer_user_journey_audit.md) · [05 testing](05_testing_quality_assessment.md) · [06 scope drift](06_scope_drift_analysis.md) · [07 completion](07_project_completion_assessment.md) · [08 roadmap](08_corrected_master_roadmap.md) · [09 decisions](09_owner_decision_register.md)

---

## 1. Original AgroSaaS vision

An **AI/ML-powered agricultural intelligence SaaS for farmers**: registration/auth → farm & crop management → yield prediction → disease/pest detection → weather intelligence → recommendations → farmer + admin dashboards → historical records → DB-backed services → secure multi-user access → optional IoT. Karnataka/India focus. Sources: `docs/Project_Report.md`, `docs/SaaS_Architecture.md`, owner-approved decisions in `docs/MASTER_AIML_REBUILD_PLAN.md` §14.

## 2. Current actual state

A **genuinely rebuilt ML/backend core** (real datasets → frozen splits → trained models → authenticated inference APIs → hardened sensor/weather services → 62 passing tests) sitting under a **partially-wired glassmorphism frontend**, with **all of it uncommitted** and **no working deployment path**. The fake-AI era is over: mock endpoints were deleted, secrets fail-fast, tenant isolation is tested, weather never fabricates.

## 3. Completed functionality

- Real crop-yield model (GradientBoosting, temporal split, test R²=0.985 with documented caveats) served via authenticated API + working UI form.
- Real 38-class plant-disease model (MobileNetV3Small+logreg, test acc 0.848, lab-domain) served via authenticated API + working upload UI.
- Auth: register/login/me, JWT, password hashing, throttling.
- Farm/crop/sensor/history REST APIs with full ownership enforcement.
- Weather: real OpenWeather current+forecast, honest failure, caching.
- IoT backend: device registry, per-device tokens, MQTT ingest with validation/dedupe.
- DB layer: SQLAlchemy + 4 Alembic migrations, verified on PostgreSQL 15.
- Tests: 56 backend + 6 ML, executed and passing (56/56 also on PG per report 47).

## 4. Partially completed

Login (no logout/password mgmt), farm mgmt (API only), crop mgmt (minimal fields, API only), yield prediction (state-level, no farm linkage, no explanation, unit unresolved), disease detection (no treatment content, lab-domain only, history mislabeled "pest"), weather (no persistence/forecast UI/ag-linkage), dashboard (real + hardcoded widgets mixed), history (API only), security (no HTTPS/revocation/shared rate limits), IoT (stale firmware, no broker/UI), MLOps (JSON registry only, mock file remains), frontend↔backend (core flows only).

## 5. Missing

Register page (`/register` → 404), all farm/crop/history/account/sensor-registration UI, recommendations engine/content, admin dashboard, i18n (README claim false), weather persistence, DB model-version registry, real Prometheus ML metrics, CI pipeline, working deployment, DB backup procedure.

## 6. Broken

- **Deployment set:** Render can't serve ML (no ML deps in requirements; `ml/` untracked); docker-compose wrong Prometheus port/missing nginx certs/no api port mapping; Vercel files contradict owner decision and retain `db.create_all()` import side-effect; GitHub Action builds nonexistent `./flask_api` with a fake ECR URI.
- **ESP32 firmware** targets the old MQTT contract and would be rejected by the current service.
- Dashboard dead inputs (district, area) and dead `pestInited` code; stale "Pest Analysis" label.

## 7. Scope drift

Yes — the project became an **ML/data-engineering platform with a demo-grade farmer UI**. The owner-approved rebuild plan deliberately prioritized real-data credibility (Phases 2–6 analog) and never scheduled farmer-facing completion (register UI, farm UI, recommendations, admin, deploy). The drift is defensible — the hardest thing to fake is done — but the product is not yet a usable farmer SaaS. Full analysis: report 06.

## 8. Technical architecture assessment

Flask monolith + SQLAlchemy/Alembic + server-rendered Jinja is **appropriate and now honest**; FastAPI/K8s claims in old docs were correctly descoped (docs still need rewriting). Gaps: triplicated rate limiters, dead `mlops.py`, legacy `app/ai/` quarantine still in tree, `ml/` package duplicated-then-bypassed by `services/ml_service.py` (acceptable thin client), JSON-file registry instead of DB registry, no service layer separation for farms (routes contain logic — minor).

## 9. Product functionality assessment

The **intelligence journey works** (login → predict → diagnose → view sensors). The **farmer journey does not**: a new user cannot register through the UI, cannot create a farm, cannot see history, gets no recommendations, and sees a dashboard that mixes real API data with hardcoded personalization. Farm context never reaches predictions — every farmer sees the same state-level number.

## 10. AI/ML assessment

Strong for a portfolio: frozen datasets with manifests, leakage-controlled features, temporal + group-constrained splits, honest metrics with known-failure analysis (Coconut unit issue, blight confusion), versioned artifacts, reproducible seeds, registry entries. Weaknesses: yield is state-level not farm-level; unit ambiguity unresolved; no explainability (SHAP), no OOD/unknown-class rejection, no calibration, no field-set validation, end-to-end Keras fine-tune abandoned (documented), model lifecycle is JSON-files not a real registry.

## 11. Security assessment

Good bones: fail-fast secrets, JWT on all private routes, ownership checks everywhere (tested IDOR), upload validation, per-device MQTT auth, range/timestamp validation, dedupe, CORS restriction, security headers, honest 503s. Missing for real users: HTTPS, token revocation/refresh, shared-store rate limiting, audit logging, localStorage JWT exposure, MQTT TLS/ACLs for remote devices.

## 12. Testing assessment

62 automated tests exist and **were executed**: 56/56 backend (SQLite) and per report 47 56/56 on PostgreSQL 15; 6/6 ML. Coverage is strong at API/ML-contract level including real model inference. Zero coverage for frontend/e2e/deploy; no CI runs them; test DBs are non-hermetic fixed paths.

## 13. Completion methodology

Report 07 gives per-area percentages with explicit denominators (e.g., Product functionality ≈35% = ~4 of ~12 farmer-journey capabilities working end-to-end; Backend ≈75%; Deployment ≈15%). No phase-averaging was used. Rollup: 1 COMPLETE / 12 PARTIAL / 3 MISSING / 1 DEFERRED / 1 BROKEN requirement.

## 14. Critical blockers

1. **Uncommitted work** — the entire rebuild exists only in the working tree.
2. **Undeployable AI** — Render/Docker install runtime-only deps; artifacts aren't in git.
3. **No onboarding path** — register page missing; farm/crop UI absent.
4. **No advice loop** — recommendations content/engine absent.
5. **No HTTPS** — blocks real users.
6. **Trust erosion** — hardcoded dashboard widgets sit beside real predictions.

## 15. Updated roadmap

Report 08 defines Tracks A–F. Headline sequence: **A1 commit+register → A2/A3 farm-crop-history UI → B1/B2 model productization → C1 weather persistence → C2 recommendations → D dashboard truthfulness → E CI+deploy+docs**. IoT stays optional (Track F). This supersedes the unfinished frontend/deploy portions of `MASTER_AIML_REBUILD_PLAN.md`.

## 16. Owner decisions required

12 open decisions in report 09 — most important: **D1 commit the work**, **D2 yield scope (state vs farm level)**, **D3 recommendations scope**, **D4 admin in v1?**, **D7 field-validation image set**, **D8 deploy confirmation**. Ten earlier decisions are already settled and not re-asked.

## 17. Recommended immediate next action

**Approve the corrected roadmap, then execute A1**: commit the current verified state and add the register page + logout — the smallest change that converts "uncommitted backend platform" into "reviewable product baseline." No further ML work is needed before product completion resumes.

---

*Audit-only exercise. No application code was modified; the uncommitted working tree is preserved. Awaiting owner approval of `08_corrected_master_roadmap.md` before any implementation.*
