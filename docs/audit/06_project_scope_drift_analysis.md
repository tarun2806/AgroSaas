# 06 — Project Scope Drift Analysis

**Audit date:** 2026-12-17 · Compares original vision (report 01) vs current implementation.

## Where the project actually is

The repository is now predominantly an **ML/data-engineering platform with a working-but-thin farmer UI**. Of ~50 audit reports, the overwhelming majority cover datasets, model training, backend hardening, and infra audits. Farmer-facing product work (register page, farm/crop/history UI, recommendations, admin) was never scheduled in the rebuild plan — the plan's Phase 9 ("Frontend & workflow integration") was only partially executed (yield + disease + sensors wiring), and Phases for farm UI, admin, recommendations, and real deployment were never defined.

## Drift classification

### 1. Preserved
- Farmer auth (register/login JWT), farm/crop/sensor/history APIs, weather service, glassmorphism dashboard shell, yield + disease inference wired to real models, tenant isolation, honest-error conventions (`mode`/`model_version`/limitations fields), IoT sensor pipeline design.

### 2. Removed
- Fake yield/pest endpoints (`yield_bp.py`, `pest.py`) — correctly deleted.
- Mock MLOps *usage* — but `utils/mlops.py` mock file still sits dead in tree.
- Vercel target — **decision made but files not removed** (`api/`, `vercel.json` still present).

### 3. Simplified
- Yield prediction: original vision implied farm-level prediction using farm area/soil/environment; delivered model is **state×crop×season average** with optional lag features. Arguably more honest, but a different product.
- Pest detection → disease detection (owner-approved rename/defer).
- SaaS_Architecture's FastAPI/K8s/Redis-queue vision → actual Flask monolith (correctly descoped, docs not fully corrected).
- Sensor firmware: real DHT22/pH ambitions → current sketch still has hardcoded humidity/pH and incompatible topic.

### 4. Changed
- Deployment target collapsed to "Render intended" but config still can't serve ML models (missing deps + untracked artifacts).
- Weather from "integrated into predictions" → standalone read-only API + dashboard badge; no persistence, no ag-insight linkage.

### 5. Postponed
- Pest ID module (owner decision), field-validation image set, real-field accuracy claims, HTTPS/TLS, DB backups, MQTT TLS/ACLs, admin dashboard, i18n, recommendations engine, model DB-registry/MLflow, Prometheus `agro_*` metrics, CI pipeline.

### 6. Added later (not in original vision docs)
- Sensor device registry with per-device tokens, message dedupe, range validation.
- Frozen dataset manifests, split strategy, 50-report audit trail, JSON model registry, leakage-field rejection on the API.

### 7. Technical work not directly serving the farmer product
- Substantial: dataset forensics (duplicate/near-dup/phash audits), 7 notebooks, 12 analysis scripts, unit audits, licence audits. **Justified** for model credibility — but it consumed the phases that would have built farmer-facing completeness.
- Dead weight: legacy `app/ai/` artifacts, `mlops.py` mock, Vercel bridge, broken GH Action, duplicate requirements.

### 8. Missing product functionality
Register UI, farm/crop management UI, farm→prediction linkage, history UI, recommendations, admin dashboard, weather persistence + ag-insights, logout/password management, sensor registration UI, e2e tests, working deployment.

### 9. Needs owner decision
See report 09 — headline items: farm-level vs state-level yield scope; recommendations scope; admin in v1?; i18n in v1?; pest module timing; deployment target confirmation now that everything is uncommitted.

## Objective verdict

**Yes, drift occurred — but it is defensible drift.** The rebuild plan (owner-approved) explicitly prioritized real-data ML credibility before product completeness, and Phase ordering put security/deploy last. The result: the hardest-to-fake part (real models, honest metrics, tenant isolation) is genuinely done; the most visible part (a farmer can onboard, manage land, get advice) is mostly unbuilt. The project is roughly at "working AI backend + demo-grade frontend," not "farmer SaaS."
