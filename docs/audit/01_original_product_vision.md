# 01 — Original Product Vision Reconstruction

**Audit date:** 2026-12-17 · **Method:** documentation + git history + code inspection. No requirement below is invented; each is traced to a source.

## Sources reviewed

| Source | Date | Nature |
|---|---|---|
| `docs/Project_Report.md` | 2024-02-19 | Original mini-project report — closest thing to a product spec |
| `README.md`, `PROJECT_STRUCTURE.md` | 2026-03 | Current-facing claims |
| `docs/SaaS_Architecture.md` | undated | Aspirational SaaS architecture doc (FastAPI/K8s — never implemented) |
| `docs/Implementation_Guide.md` | undated | Code snippets guide (FastAPI/JWT/MQTT/i18n examples) |
| `docs/ULTIMATE_PROJECT_REPORT.md` | 2026-03-18 | "Production-ready prototype" claim report |
| `docs/MLOps_Monitoring_Guide.md` | undated | Prometheus/drift claims (partially false at the time) |
| `docs/MASTER_AIML_REBUILD_PLAN.md` | 2026-12-16 | Prior audit + owner-approved rebuild plan (46 decisions context) |
| `datasets/reports/00–50` | 2026-12-16/17 | Phase execution reports (datasets → ML → backend → weather/IoT → Postgres → readiness) |
| Git history (`git log`) | — | 10 commits, Mar 2026; initial commit "Full-Stack AI Agriculture Platform" |

## Reconstructed original vision

The project began (per `Project_Report.md`, a "Third Year Mini Project") as an **AI-driven agricultural management system for farmers**, Karnataka-focused, with three pillars:

1. **Crop yield prediction** — predict expected harvest (tons/ha) from region, crop, area, soil type, and environmental data (temp/humidity/soil moisture). Originally RandomForest on synthetic/regional data.
2. **Pest detection** — CNN image classification of crop pests (Aphids, Stem Borers, Cutworms, Thrips, Armyworms) with fertilizer/treatment advice.
3. **Sensor integration** — Arduino/ESP32 temperature, humidity, soil moisture, pH; simulation first, real hardware later.

Evolution documented in later docs added: SaaS multi-user layer (users/farms/crops/prediction history — `SaaS_Architecture.md`), JWT auth, weather API integration, MQTT IoT pipeline, Prometheus monitoring, glassmorphism dashboard, bi-lingual (English/Kannada) ambition.

**Owner-approved scope decisions (MASTER_AIML_REBUILD_PLAN §14, 2026-12-16):**
- Deployment: **Render only**; Vercel target removed.
- Dataset geography: **India-wide, Karnataka demo region**.
- "Pest Analysis" → **"Crop Disease Detection"**; true pest ID deferred to a future module.
- Model hosting: small verified models bundled with deployment artifact.
- IoT: local/demo broker first; production IoT later.
- Auth: email/password + JWT for v1.

## Requirements register (documented)

| # | Requirement | Source | Status in vision |
|---|---|---|---|
| R1 | Farmer registration & authentication | SaaS_Architecture §3–4, Project_Report | Core |
| R2 | Farm management (CRUD, location, area, soil) | SaaS_Architecture `farms` table, §4 `/farms` | Core |
| R3 | Crop management (records, seasons, planting/harvest) | SaaS_Architecture `crops` table | Core |
| R4 | Crop yield prediction (real model, honest metrics) | Project_Report §2.1, rebuild plan §3.A | Core |
| R5 | Crop disease detection from leaf images | Rebuild plan §3.B (owner decision #3) | Core (renamed from pest) |
| R6 | Pest identification | Project_Report §2.2 | **Deferred** (owner decision #3 — needs own dataset) |
| R7 | Weather information & ag-weather intelligence | README, rebuild plan §3.C | Core |
| R8 | Agricultural recommendations/insights | Project_Report §2.2 (fertilizer advice), SaaS dashboard | Core (thinly specified) |
| R9 | Farmer dashboard | dashboard.html, SaaS_Architecture | Core |
| R10 | Admin dashboard | SaaS_Architecture roles (`admin`), SaaS_Cloud_Deployment | Documented but never specified in detail |
| R11 | Historical prediction & ag records | SaaS_Architecture `predictions` table, `/history` | Core |
| R12 | DB-backed services | SaaS_Architecture PostgreSQL schema | Core |
| R13 | Secure multi-user access | SaaS_Architecture JWT/OAuth2 | Core |
| R14 | Optional IoT/sensor integration | Project_Report §2.3, rebuild plan §3.D, owner decision #5 | Optional |
| R15 | Frontend/backend integration | PROJECT_STRUCTURE, reports 29 | Core |
| R16 | Bi-lingual EN/KN support | README, Implementation_Guide §4 | Claimed; never verified in code |
| R17 | Real-time sensor streaming (websockets) | SaaS_Architecture §4 `/sensors/live` | Aspirational only |
| R18 | Model registry/versioning/monitoring | Rebuild plan §5, MLOps guide | Core to rebuild (engineering requirement) |

## What the "original vision" actually is

A **farmer-facing decision-support SaaS**: register → manage farms/crops → get yield forecasts, diagnose leaf disease, see weather, receive recommendations, review history — with optional field sensors. The current codebase has largely become an **ML/backend platform** (datasets, frozen splits, trained artifacts, hardened APIs) with a thin farmer UI on top. Whether that drift matters is analyzed in report 06.
