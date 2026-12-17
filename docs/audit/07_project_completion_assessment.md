# 07 — Project Completion Assessment

**Audit date:** 2026-12-17 · Method: evidence-based feature completion against the requirement register (report 01/03). Percentages are weighted checklists, not phase averages — each denominator is stated.

## Per-area assessment

| Area | Score | Denominator & basis |
|---|---|---|
| **Product functionality** (farmer-facing) | **~35%** | Of ~12 farmer-journey capabilities (register UI, login, farm CRUD UI, crop mgmt, weather view, yield, disease, recommendations, dashboard, history, account mgmt, sensor UI): ~4 work end-to-end (login, yield, disease, partial sensors/weather). APIs exist for most of the rest but are unreachable by a user. |
| **Frontend** | **~40%** | 2 templates exist and are attractive; yield/disease/sensor views genuinely wired. Missing: register, farm/crop/history/admin UIs, farm selector, logout; hardcoded stats/user/weather/chart remain; dead inputs (district, area); no tests. |
| **Backend** | **~75%** | APIs are real, validated, ownership-scoped, tested (56 passing). Missing: farm→prediction linkage, crop season/harvest fields, weather persistence, model-version DB tables, admin surface, logout/revocation, consolidated rate limiting. |
| **Database** | **~70%** | Core schema solid; 4 verified migrations; PG-tested. Missing vs plan: `weather_observations`, `model_versions`, `crop_disease_results`, farm lat/lon, crop season/harvest fields, audit log. |
| **AI/ML** | **~80%** | Both models real, frozen data, honest metrics, versioned artifacts, registry JSONs, reproducible. Gaps: no SHAP/explainability, no OOD rejection, no field-set eval, no promotion lifecycle, unit ambiguity unresolved, state-level (not farm-level) yield. |
| **Weather** | **~55%** | Real provider, caching, honest failure, 2 endpoints. Not persisted, forecast unused by UI, no ag-decision linkage, single-provider (no Open-Meteo fallback per plan). |
| **Recommendations** | **~5%** | Only model `limitations` text. No engine, no content, no history. Effectively missing. |
| **Admin functionality** | **0%** | Nothing implemented; not specified beyond a role name in a doc. |
| **Security** | **~65%** | Strong for code: fail-fast secrets, JWT, ownership, upload validation, throttles, headers, CORS. Missing: HTTPS, token revocation/refresh, shared-store rate limits, audit logging, MQTT TLS/ACLs, localStorage JWT risk. |
| **Testing** | **~55%** | API+ML suites genuinely strong (62 tests total, executed). Zero e2e/frontend/deploy tests; no CI; non-hermetic test DBs. |
| **DevOps** | **~20%** | Compose/render/Dockerfile exist but broken/incomplete (wrong ports, missing certs, no ML deps, fake CI, Vercel leftovers, all work uncommitted). |
| **Deployment readiness** | **~15%** | Nothing deployable today: ML deps absent from requirements, artifacts+code untracked, no HTTPS, no backups, broken workflows. Report 50's "ready" verdict predates the uncommitted-state reality. |
| **IoT (optional)** | **~45%** | Backend pipeline is good (registry, auth, dedupe, validation, tests). Firmware incompatible; no broker in compose; TLS/ACLs pending; registration UI absent. Correctly optional. |

## Requirement status rollup (from report 03)

- COMPLETE: 1 · PARTIAL: 12 · MISSING: 3 · DEFERRED: 1 · BROKEN: 1 (deployment) · OPTIONAL-partial: IoT

## Critical blockers to a usable product

1. **All rebuild work is uncommitted** — nothing can deploy or be reviewed as a unit.
2. **Deployment can't serve AI** — `requirements.txt` lacks ML deps; `ml/` artifacts aren't in git; Render would 503 every prediction.
3. **No farmer onboarding path** — register page missing; farm/crop management API-only.
4. **No recommendations content** — the "intelligence → advice" loop is absent.
5. **HTTPS absent** — JWT in localStorage over HTTP is not shippable to real users.
6. **Dashboard mixes real and fabricated-looking data** — hardcoded stats/weather/user undermine trust in the real predictions next to them.
