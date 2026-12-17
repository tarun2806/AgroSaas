# AgroSaaS — Owner Review & Final Execution Plan

**Prepared:** 2026-12-17 · **Status:** REVIEW DOCUMENT — no implementation authorized yet
**Basis:** full source-code audit (`docs/audit/00`–`09`), tests executed during audit (56 backend + 6 ML = 62, all passing; 56/56 also verified on PostgreSQL 15 per `datasets/reports/47`).
**Companion docs:** `docs/audit/08_corrected_master_roadmap.md` (detailed phase specs), `docs/audit/09_owner_decision_register.md` (decision table this document expands).

---

## 1. Executive summary

AgroSaaS has crossed the hardest credibility threshold: **the AI is real**. Both models (crop-yield forecaster, 38-class plant-disease classifier) are trained on documented datasets, served through authenticated APIs, and exercised by 62 passing tests. The fake/mock era is verifiably over.

What is missing is the **product around the AI**: a farmer cannot register through the UI, cannot create or manage a farm or crop, cannot see their prediction history, and receives no recommendations. The dashboard still shows some hardcoded values beside real predictions. Nothing is committed to git yet, and no deployment configuration can actually serve the models.

**Bottom line:** the engine is built and tested; the vehicle (farmer-facing app + deployment) is half-built. The corrected roadmap finishes the vehicle without retraining or re-auditing anything.

## 2. Original product vision (reconstructed)

Sources: `docs/Project_Report.md` (2024 mini-project), `docs/SaaS_Architecture.md`, README claims, and owner decisions recorded in `MASTER_AIML_REBUILD_PLAN.md` §14.

The intended product is a **farmer-facing agricultural decision-support SaaS**:

- Register/login; manage farms (location, area, soil) and crops (seasons, planting/harvest).
- AI crop-yield prediction; leaf-image disease diagnosis; weather intelligence; agricultural recommendations; prediction history.
- Farmer dashboard; admin dashboard; secure multi-user data isolation.
- Database-backed services; optional IoT/sensor telemetry (explicitly optional — never a blocker).
- Pest *identification* was in the earliest vision but is **deferred by owner decision** — the current disease model must never be relabeled as pest ID.

## 3. Current verified project status

Statuses below were verified in source and by test execution, not taken from reports.

| Capability | Status | One-line evidence |
|---|---|---|
| Registration API | PARTIAL | `POST /api/auth/register` works + tested; **no register page exists** (`/register` → 404) |
| Login / JWT auth | PARTIAL | Real login flow works in browser path; no logout, no password change, no token revocation |
| Farm management | PARTIAL | Full ownership-scoped CRUD API (`api/farms.py`) + tests; **zero UI** |
| Crop management | PARTIAL | Basic crop records API; no season/harvest fields, no edit/delete, no UI |
| Yield prediction | PARTIAL | Real model + working form; but **state-level average** (not farm-level), no farm linkage, no explanation, dataset unit unresolved |
| Disease detection | PARTIAL | Real 38-class model + working upload UI; no treatment/recommendation content, lab-domain accuracy only (0.848), history mislabeled `"pest"` |
| Pest identification | DEFERRED | Owner decision; old endpoints deleted; disease model is not pest ID |
| Weather | PARTIAL | Real OpenWeather current+forecast APIs, honest failure; no DB persistence, forecast unused by UI, header badge still hardcoded |
| Recommendations | MISSING | No engine, no content; only model `limitations` text returned |
| Farmer dashboard | PARTIAL | Real calls for yield/disease/sensors/weather; hardcoded user, weather badge, 2 stat cards, chart, "insights" text remain |
| History | PARTIAL | `GET /api/history` works, user-scoped; no UI, no filters/pagination |
| Admin dashboard | MISSING | No role field, no routes, no UI; only mentioned in an old architecture doc |
| Backend APIs / DB | COMPLETE-ish | 7 blueprints, 4 verified Alembic migrations, PostgreSQL 15 tested; minor gaps (weather/model tables absent) |
| Security & isolation | PARTIAL→good | JWT everywhere needed, IDOR-tested ownership, fail-fast secrets, upload validation, throttles; missing HTTPS, revocation, shared rate-limit store |
| IoT (optional) | PARTIAL | Backend pipeline solid (registry, per-device tokens, dedupe, tests); **firmware incompatible** with current MQTT contract; no broker/UI |
| Deployment | BROKEN→not ready | See §7 |
| Tests | GOOD at API level | 62 passing (executed); zero e2e/frontend/CI coverage |

## 4. Review of the 12 owner decisions

Each decision states what's needed, consequences of alternatives, dependencies, recommendation, and postponement impact. **Nothing here is decided for you — recommendations are advisory.**

### D1 — Commit the uncommitted rebuild
- **Decision:** commit all current work (ml/, datasets processed+metadata, tests, new APIs, audit docs) to git.
- **Why:** every new component exists only in the working tree. No CI, no deploy, no reviewable baseline is possible otherwise. Risk of accidental loss.
- **Alternatives:** (a) commit now — recommended; (b) keep uncommitted — unacceptable for anything beyond local demo.
- **Dependencies:** none. **Postpone:** blocks everything downstream (deploy, CI).
- **Recommendation:** commit, ideally as a few logical commits (datasets+ml, backend+tests, docs/audit).

### D2 — Yield prediction scope: state-level vs farm-level
- **Decision:** what the yield number *means* to the farmer.
- **Why:** the trained model predicts **state × crop × season averages** — honest, but not "my farm's yield." Farm-level prediction would need farm-level training data that does not exist; faking it would violate the no-fabrication rule.
- **Alternatives:** (a) keep state-level, label clearly ("regional average forecast"); (b) attempt farm-level now — requires new data sources, new model, new evaluation (weeks of ML work, uncertain data availability); (c) hybrid: state-level now + farm-level research track later.
- **Dependencies:** A2 (farm entities exist either way); affects B1 and dashboard copy.
- **Postpone:** API can ship as-is with honest labeling; farm context can be attached to history without changing the model.
- **Recommendation:** **(a)/(c)** — ship state-level with clear labeling; revisit farm-level only if suitable data is found.

### D3 — Recommendations scope
- **Decision:** what "agricultural recommendations" means for v1.
- **Why:** original vision included advice (e.g., fertilizer guidance); current code has none — the old placeholder endpoint was correctly deleted.
- **Alternatives:** (a) rule-based v1: disease→treatment info + weather→agronomic notes + yield caveats, labeled "guidance, not agronomic advice"; (b) curated content database per crop/disease (higher quality, more authoring effort, needs sourcing/verification); (c) LLM-generated advice (cheap to build, risky for correctness/liability — not recommended without guardrails).
- **Dependencies:** B2 (disease info content), C1 (weather persistence optional but useful).
- **Postpone:** product works without it, but the "decision-support" promise is hollow; dashboard stays informational only.
- **Recommendation:** **(a) now, evolve to (b)** — ship honest rule-based cards; invest in verified content if the product succeeds.

### D4 — Admin dashboard in v1?
- **Decision:** whether platform administration is in the first release.
- **Why:** original vision listed it; nothing exists; `User` has no role field.
- **Alternatives:** (a) defer UI but add a `role` column now (one cheap migration) so it's not blocked later; (b) build minimal admin now (user list, model versions) — delays farmer features; (c) drop admin entirely.
- **Dependencies:** none technical; affects schema if (a).
- **Postpone:** adding `role` later is still cheap; no urgency either way.
- **Recommendation:** **(a)** — add the column, defer the UI until post-launch.

### D5 — Bi-lingual (English/Kannada) in v1?
- **Decision:** is i18n a launch requirement?
- **Why:** README claims it; zero i18n code exists.
- **Alternatives:** (a) defer and remove the README claim; (b) build i18n now — significant template/JS work for every string.
- **Postpone:** purely a product-market decision; Kannada-first users are a real audience for Indian agriculture apps.
- **Recommendation:** **(a) for v1**, revisit for regional rollout; fix the README claim either way.

### D6 — Pest identification module timing
- **Decision:** when/if true pest ID happens.
- **Why:** already deferred by owner (rebuild plan §14.3) — needs its own insect-labelled dataset and evaluation; disease weights must never be relabeled.
- **Alternatives:** keep deferred (recommended) / start dataset search now in parallel (low cost, no code) / revive now (not recommended — splits focus).
- **Postpone:** no cost; it's already correctly parked.
- **Recommendation:** **keep deferred**; optionally begin dataset scouting as a background research task.

### D7 — Real-field disease validation set
- **Decision:** acquire field photos (PlantDoc or owner-collected) to measure real-world accuracy before public claims.
- **Why:** current 0.848 accuracy is on controlled PlantVillage images; field performance will be lower — the product must say so honestly (UI already carries the caveat).
- **Alternatives:** (a) acquire before launch — recommended for any real-user deployment; (b) launch portfolio-only with caveat — acceptable for demo/portfolio.
- **Dependencies:** external data acquisition (licence check needed); not a code task.
- **Postpone:** fine for portfolio/demo; risky for real farmers.
- **Recommendation:** **(a) before real-user launch**; (b) acceptable for portfolio demo.

### D8 — Deployment target confirmation
- **Decision:** confirm Render as the single production target and approve removing Vercel artifacts.
- **Why:** owner already chose Render (decision #1) but `api/`+`vercel.json` still exist; docker-compose and the GitHub Action contradict it; nothing can deploy until ML deps + artifacts are handled.
- **Alternatives:** (a) Render only (recommended, matches prior decision); (b) re-open target choice — would re-open settled ground.
- **Dependencies:** D1 (must commit first).
- **Postpone:** leaves four contradictory configs in tree; any deploy attempt fails or serves 503s.
- **Recommendation:** **confirm Render**; delete `api/`, `vercel.json`, fix/remove `deploy.yml`; fix compose defects or mark it dev-only.

### D9 — JWT storage: localStorage vs HttpOnly cookie
- **Decision:** how the browser stores the session token.
- **Why:** localStorage is XSS-exposed; acceptable for portfolio, risky with real users — and only matters once HTTPS exists.
- **Alternatives:** (a) keep localStorage for v1 demo; (b) move to cookie+CSRF now — touches every API call.
- **Dependencies:** D8/HTTPS (cookies without HTTPS are worse).
- **Postpone:** fine until real users; must be decided before public launch.
- **Recommendation:** **(a) now, (b) at HTTPS milestone**.

### D10 — ESP32 firmware: update or mark demo-only
- **Decision:** the `.ino` file targets the *old* MQTT contract (topic `farm/sensors/data`, no token, hardcoded humidity/pH) and would be rejected by the current service.
- **Why:** shipping stale firmware misrepresents IoT readiness.
- **Alternatives:** (a) update firmware to new contract (`agro/sensors/<device_id>` + token + message_id + real sensors) in optional Track F; (b) mark it "reference/demo" in docs now; (c) leave as-is (not recommended — it's misleading).
- **Dependencies:** none; optional track.
- **Postpone:** low cost; but docs should not imply it works.
- **Recommendation:** **(b) now** (honest labeling), **(a)** when IoT track is scheduled.

### D11 — Weather provider fallback (Open-Meteo)
- **Decision:** add a keyless fallback provider per rebuild plan §3.C?
- **Why:** single-provider outage currently = weather feature down (honest 503, but down).
- **Alternatives:** (a) add Open-Meteo fallback flagged `is_fallback` (recommended — cheap, already planned); (b) single provider.
- **Dependencies:** none; fits C1 weather persistence work.
- **Postpone:** acceptable; weather is non-critical path.
- **Recommendation:** **(a)** during C1.

### D12 — Account deletion / data retention policy
- **Decision:** what happens to user data on request / at end of life.
- **Why:** no endpoint or policy exists; matters once real users exist.
- **Alternatives:** (a) defer, document honestly; (b) implement delete-account endpoint now (moderate work: cascade deletes exist for farms; need user-level cascade audit).
- **Postpone:** low risk pre-launch; required before real user data.
- **Recommendation:** **(a) defer**, add to pre-launch checklist.

## 5. Recommended decisions (summary for approval)

| # | Recommended | One-line rationale |
|---|---|---|
| D1 | **Approve commit** | Nothing else is possible without it |
| D2 | State-level v1, labeled; farm-level as research | Honest + no data exists for farm-level |
| D3 | Rule-based recommendations v1 → curated content later | Closes advice loop cheaply and honestly |
| D4 | Add `role` column now; defer admin UI | Cheap insurance, doesn't delay farmers |
| D5 | Defer i18n; fix README claim | Significant work; not launch-critical |
| D6 | Keep pest ID deferred | Already decided; needs own dataset |
| D7 | Field-validation set before real-user launch | Honesty requirement for ag claims |
| D8 | Confirm Render-only; remove Vercel artifacts | Matches prior owner decision |
| D9 | localStorage now → cookie+CSRF with HTTPS | Sequenced correctly |
| D10 | Label firmware demo-only now; update in Track F | Stops misleading IoT claims |
| D11 | Add Open-Meteo fallback during C1 | Cheap resilience, already planned |
| D12 | Defer deletion policy; document | Pre-launch checklist item |

## 6. Corrected implementation sequence

Roadmap validated (report 08 reviewed): ordering is sound — product gaps precede deployment; ML work is integration, not retraining; IoT optional; pest deferred. Below is the consolidated sequence with statuses.

### Phase R0 — Baseline commit & honesty fixes *(needs D1, D8, D10 approval)*
- **Objective:** make current state reviewable and honest.
- **Preserve:** everything verified (models, APIs, tests, datasets metadata).
- **Tasks:** commit work; delete `api/`+`vercel.json`; fix/remove broken `deploy.yml`; mark ESP32 firmware demo-only in docs; delete dead `utils/mlops.py`; remove or quarantine `app/ai/` legacy artifacts decision.
- **Status of inputs:** code COMPLETE; git state MISSING; deploy configs BROKEN.
- **Deps:** D1, D8, D10.
- **Acceptance:** `git status` clean after commit; repo contains one deploy story; no mock/dead AI files served.
- **Tests:** existing 62 stay green; no new tests required.
- **Risks:** committing `ml/artifacts` size (~100+ MB) — decide Git-LFS vs artifact-fetch script vs accept size. **Owner sub-decision needed.**
- **Owner approvals:** D1, D8, D10 (+ artifact-storage choice).

### Phase R1 — Farmer onboarding (register + logout)
- **Objective:** a new user can join and leave.
- **Preserve:** auth API (tested).
- **Tasks:** register page (new template or modal); wire login.html `/register` link; logout button + token clearing; session-expired handling already exists.
- **Status:** API COMPLETE; UI MISSING.
- **Deps:** R0.
- **Acceptance:** register→login→dashboard→logout journey works in browser.
- **Tests:** manual checklist + existing auth tests.
- **Owner approvals:** none beyond R0.

### Phase R2 — Farm & crop management UI
- **Objective:** farmers manage land and crops.
- **Preserve:** `api/farms.py` (complete, tested).
- **Tasks:** farms list/create/edit/delete UI; farm selector (persist choice); crops add/list/status UI; optional schema adds (lat/lon, area_unit, season, expected/actual yield → migration); link farm context into dashboard widgets.
- **Status:** API COMPLETE; UI MISSING; schema PARTIAL.
- **Deps:** R1.
- **Acceptance:** 2 farms, crops added, farm switching changes dashboard data.
- **Tests:** extend backend tests for new fields; manual UI checklist.
- **Risks:** schema additions need migration + PG re-verification.
- **Owner approvals:** D4 (`role` column can ride along); confirm optional farm fields.

### Phase R3 — Dashboard truthfulness + history + account
- **Objective:** every widget real or labelled; users see their records.
- **Preserve:** real API integrations already wired.
- **Tasks:** replace hardcoded user/weather/stats/chart with API data or remove; history view (filters); account page (profile, password change endpoint); rename "Pest Analysis"→"Crop Health"; remove dead inputs.
- **Status:** PARTIAL → target COMPLETE.
- **Deps:** R2 (farm selector), C-weather optional.
- **Acceptance:** report-31 honesty rules hold — no fabricated values presented as real.
- **Tests:** manual QA + optional Playwright smoke.
- **Owner approvals:** none.

### Phase R4 — ML productization (no retraining)
- **Objective:** connect models to farm reality and advice.
- **Tasks:** B1 — farm/crop linkage in prediction history + optional explanation; B2 — verified disease info/treatment content + history type fix ("pest"→"disease"); B3 — DB `model_versions` table + `/api/models` + delete `mlops.py` + optional real Prometheus counters.
- **Status:** models COMPLETE; integration PARTIAL; registry PARTIAL; monitoring MISSING.
- **Deps:** R2 (farm entities), D2 (yield labeling), D3 (content scope).
- **Acceptance:** predictions link to farm records; disease classes have sourced info or explicit pending state; model versions queryable; no mock code remains.
- **Tests:** linkage/content/registry tests; inference contract unchanged.
- **Owner approvals:** D2, D3.

### Phase R5 — Weather persistence + recommendations
- **Objective:** weather becomes intelligence; advice loop closes.
- **Tasks:** `weather_observations` table + persist reads + history endpoint; Open-Meteo fallback (D11); recommendation service (rule-based per D3) + dashboard cards.
- **Status:** weather API COMPLETE; persistence MISSING; recommendations MISSING.
- **Deps:** R3, R4-B2, D3, D11.
- **Acceptance:** observations stored with provenance; recommendations sourced from real data, labelled guidance.
- **Tests:** persistence/history/rule unit tests.
- **Owner approvals:** D3, D11.

### Phase R6 — Backend hardening & CI
- **Objective:** production-grade baseline.
- **Tasks:** `/ready` endpoint; consolidate rate limiters; token revocation/refresh decision; audit logging; fix SQLite path ambiguity; `ci.yml` (lint, backend tests on fresh DB, ml tests, alembic smoke, docker build); remove/fix `deploy.yml`.
- **Status:** PARTIAL → target COMPLETE.
- **Deps:** R0.
- **Acceptance:** green CI; security checklist from report 50 closed or waived.
- **Tests:** CI itself is the test.
- **Owner approvals:** D9 timing (cookie auth deferred to HTTPS milestone).

### Phase R7 — Deployment (Render, single target)
- **Objective:** one live environment serving real predictions.
- **Tasks:** requirements += ML deps (CPU-pinned); artifact delivery per owner decision #4 (image-bake vs fetch — verify Render disk/size); env vars; `flask db upgrade` already present; `/health`+`/ready`; HTTPS via Render; nginx/prometheus compose fixes or dev-only label; DB backup procedure documented.
- **Status:** BROKEN → target working.
- **Deps:** R0–R6, D8.
- **Acceptance:** production URL returns real yield+disease predictions end-to-end; health truthful.
- **Tests:** deploy smoke + full suite on staging.
- **Risks:** Render free-tier RAM vs TF model load — must verify cold-start; fallback = quantize/document limits honestly.
- **Owner approvals:** D8 confirmed; artifact-delivery sub-decision.

### Phase R8 — Docs honesty pass
- **Objective:** documentation matches verified reality.
- **Tasks:** rewrite README/PROJECT_STRUCTURE/ULTIMATE_PROJECT_REPORT/SaaS_Architecture/MLOps guide/Implementation_Guide claims; keep audit trail.
- **Deps:** R7 (final truth).
- **Acceptance:** line-by-line docs audit; no unverifiable claims.

### Optional Track F — IoT (anytime after R2)
- Firmware contract update (D10a), mosquitto in compose, TLS/ACLs before remote devices, sensor registration UI. **Blocks nothing.**

### Explicitly out of scope for this plan
- Pest identification module (DEFERRED — D6).
- Farm-level yield model (research track — D2).
- Admin dashboard UI (post-launch — D4).
- Bi-lingual UI (deferred — D5).
- LLM-based recommendations (not recommended — D3).

## 7. Deployment & infrastructure strategy

**Target: Render only** (confirms prior owner decision). Concretely:

1. **Commit first** — deploys build from git; today nothing would deploy correctly.
2. **Requirements:** runtime `requirements.txt` needs the ML subset (joblib, scikit-learn, pandas, numpy, tensorflow-cpu or equivalent, pillow). Decide pinned CPU-only TF to control image size/RAM.
3. **Artifacts:** `ml/artifacts` must reach the server — options: bake into Docker image (simplest per owner decision #4, verify ~size), or fetch from release storage at build. **Sub-decision for owner.**
4. **Remove contradictions:** `api/` + `vercel.json` (Vercel), broken `deploy.yml` (fake ECR/EC2), compose defects (prometheus `api:5000`→`8000`, missing nginx certs, api port mapping, no MQTT broker) — fix or label dev-only.
5. **Alembic is sole schema path** — `flask db upgrade` stays in Render build; `db.create_all()` must not run at import (only remains in `api/index.py`, removed with Vercel, and test fixtures).
6. **Health:** Flask `/health` is truthful; nginx `/health` returns static OK (fix or bypass); add `/ready`.
7. **Secrets:** Render `generateValue` for SECRET/JWT keys; `OPENWEATHER_API_KEY`, `CORS_ORIGINS` set manually; `.env` never committed (verified).
8. **Backups:** define PG backup/restore procedure before real user data (currently none).
9. **HTTPS:** Render provides TLS; required before real users (JWT in localStorage — see D9).

## 8. Testing & acceptance strategy

- **Existing:** 56 backend + 6 ML tests, executed green on SQLite; 56/56 verified on PG15. Keep them green as the regression floor.
- **Per phase:** every phase lists acceptance criteria in §6; new endpoints get contract tests in the same style (test client, real models where cheap).
- **Add in R6:** CI workflow running lint + backend tests (fresh SQLite per run — fix the fixed-`/tmp` path issue) + ml tests + alembic upgrade smoke + docker build.
- **Add in R3:** first browser-level smoke (manual checklist acceptable; Playwright optional).
- **Deploy gate (R7):** production `/health` + `/ready` truthful; real prediction curl evidence in PR.
- **Honesty rule (unchanged):** tests verify behavior/contracts; accuracy claims require eval artifacts — never "tests pass" as proof of agronomic quality.

## 9. Risks & external dependencies

| Risk | Impact | Mitigation |
|---|---|---|
| Render free-tier can't load TF model (RAM/cold start) | ML endpoints 503 in prod | CPU-only TF, small backbone already; measure; document limits honestly; consider Render paid tier decision |
| `ml/artifacts` size vs git/repo limits | Can't commit or deploy | Sub-decision: LFS / fetch-script / accept size |
| Field accuracy lower than lab 0.848 | Overclaiming risk | D7 field set before real-user launch; UI caveats already present |
| Yield unit ambiguity unresolved | Wrong absolute values | Already disclosed in API `unit_note`; D2 labeling reinforces "relative" framing |
| Dataset licences (PlantVillage non-commercial per report 16) | Legal exposure if commercialized | Owner awareness; portfolio use only until clarified |
| External data needs (field images, farm-level yield data) | Blocks D7 / farm-level yield | Owner/external task, not code |
| Secrets rotation | Compromise if `.env` keys were ever shared | Rotate OPENWEATHER_API_KEY, DB creds, JWT/SECRET before deploy (report 50 checklist) |

## 10. Explicit owner approval checklist

Please mark each:

- [ ] **D1** Commit all current work to git (with artifact-storage sub-choice: Git-LFS / fetch-script / accept size)
- [ ] **D2** Yield scope: state-level labeled v1 (+ farm-level research later) — Y / N / other: ___
- [ ] **D3** Recommendations: rule-based v1 → curated content later — Y / N / other: ___
- [ ] **D4** Add `role` column now, defer admin UI — Y / N
- [ ] **D5** Defer i18n, fix README claim — Y / N
- [ ] **D6** Keep pest ID deferred — Y / N
- [ ] **D7** Field-validation set required before real-user launch (portfolio demo exempt) — Y / N
- [ ] **D8** Confirm Render-only; remove Vercel artifacts — Y / N
- [ ] **D9** localStorage JWT now → cookie+CSRF at HTTPS milestone — Y / N
- [ ] **D10** Label ESP32 firmware demo-only now; update in Track F — Y / N
- [ ] **D11** Add Open-Meteo fallback during weather persistence phase — Y / N
- [ ] **D12** Defer account-deletion policy to pre-launch checklist — Y / N
- [ ] **Roadmap R0–R8** approved as the execution sequence — Y / N
- [ ] **Phase R0 authorized to start** after approvals — Y / N

## 11. Tasks authorized only after approval

Until the checklist above is approved, **no implementation begins**. Once approved, the first authorized task is:

> **Phase R0 — Baseline commit & honesty fixes:** commit the verified working tree, remove Vercel artifacts, fix/remove the broken deploy workflow, mark the ESP32 firmware demo-only, and delete the dead `mlops.py` mock — nothing more.

Everything else (R1 onward) proceeds phase-by-phase with the acceptance criteria and tests listed in §6.

---

*Prepared for owner review. No application code, schemas, datasets, or artifacts were modified in producing this document.*
