# 10 — Crop Yield Feature Availability Audit

**Purpose:** decide which columns may legally/realistically be used as model
features for the AgroSaaS yield predictor — i.e., which are knowable at prediction
time. This is a leakage audit, not a modeling decision.

## Dataset grain (critical context)

Each row = **State × Crop × Season × Year aggregate** (e.g., "Rice, Kharif,
Assam, 2010"). It is NOT a single farm/field observation. Consequences:

- Weather/fertilizer/pesticide values are **seasonal or annual totals for the
  whole state-crop combination**, not field measurements.
- A farmer-facing prediction must therefore be framed as: *"predict the
  state-level yield outcome for crop C, season S, year Y"* or *"predict next
  season's yield using only information available now."*

## Per-feature availability classification

| Feature | Represents | Before planting? | During season? | After harvest? | Leakage risk | AgroSaaS-usable? | Verdict |
|---|---|---|---|---|---|---|---|
| `Crop` | crop identity | ✅ yes | ✅ | ✅ | none | ✅ (user selects) | **AVAILABLE** |
| `State` | geography | ✅ yes | ✅ | ✅ | none (proxy for climate/soil) | ✅ (farm location) | **AVAILABLE** |
| `Season` | Kharif/Rabi/etc. | ✅ yes | ✅ | ✅ | none | ✅ | **AVAILABLE** |
| `Crop_Year` | year | ✅ yes | ✅ | ✅ | temporal trend only | ✅ | **AVAILABLE** (as year index / lag features) |
| `Annual_Rainfall` | **season/annual rainfall TOTAL** | ❌ unknown at sowing | ⚠️ partially (rainfall-to-date) | ✅ total only known at season end | **HIGH if used naively** — the seasonal total is not known until the season finishes | ⚠️ only via **forecast** or **rainfall-to-date** features, or prior-year rainfall | **CONDITIONAL — see below** |
| `Fertilizer` | **season total fertilizer use** (state×crop aggregate) | ❌ decisions happen during season | ⚠️ applied through season | ✅ final total known only at harvest | **HIGH — post-hoc management outcome, not an exogenous predictor** | ❌ a farmer cannot report next season's state-level fertilizer total | **EXCLUDE for prediction; may use prior-year values only** |
| `Pesticide` | **season total pesticide use** | ❌ | ⚠️ | ✅ | **HIGH — same as fertilizer; also reflects pest pressure (collider)** | ❌ | **EXCLUDE** |
| `Production` | total output | — | — | ✅ | **mechanical component of Yield** | — | **EXCLUDE (leakage)** |
| `Area` | sown area | ⚠️ known at sowing for the farm, but here it is the *state aggregate* | — | ✅ | mechanical component of Yield | ⚠️ farm-level area ≠ state aggregate area | **EXCLUDE for yield-rate target** |
| `Yield` | target | — | — | ✅ | is the target | — | **TARGET** |

## Key conclusions

1. **The only fully-safe contemporaneous features are `Crop`, `State`,
   `Season`, `Crop_Year`** plus engineered *prior-period* features (lagged
   yield, prior-year rainfall/fertilizer). Everything else in the row is either
   a component of the target or a season-end outcome.

2. **`Annual_Rainfall` is conditionally usable**: the *total* for the season is
   only known at season end. Defensible uses:
   - prior-year(s) rainfall as a climate feature, or
   - a **forecast** rainfall feature at prediction time (requires weather
   integration — Phase 8), or
   - rainfall-to-date if predicting mid/late-season.
   Using the same-season total to predict same-season yield is **target-side
   leakage in spirit** (it is legitimately exogenous weather, but unavailable
   at decision time for a pre-season forecast). For an *end-of-season
   estimate* it is acceptable — the prediction scenario must be declared.

3. **`Fertilizer`/`Pesticide` must be excluded as same-period features.** They
   are management *outcomes* aggregated post-season; using them predicts yield
   partly from itself (farmers fertilize more where yield potential is high —
   confounding). Prior-year values are permissible as slow-moving proxies.

4. **Recommended prediction scenario (realistic & defensible):**
   *"Given crop, state, season, year, and historical climate/management
   context, predict the per-hectare yield outcome."* Practically this means
   features = crop/season/state encodings + year + **lagged features**
   (prior-year yield for that state-crop, prior-year rainfall, prior-year
   fertilizer/pesticide intensity) + optionally current-season forecast
   rainfall. Same-season realized totals are excluded.

5. **Alternative weaker-but-simpler scenario:** predict *current-season*
   yield at season end using season totals (rainfall, fertilizer, pesticide).
   This is a legitimate "nowcast"/reporting model, easier to make accurate,
   but NOT a pre-season decision tool. The product copy must not claim
   pre-season forecasting if this is what ships.

## Feature verdict summary

| Feature | Verdict |
|---|---|
| Crop, State, Season, Crop_Year | ✅ USE |
| Annual_Rainfall (same season) | ⚠️ ONLY for end-of-season nowcast; otherwise use lagged/forecast |
| Annual_Rainfall (prior years, lagged) | ✅ USE |
| Fertilizer / Pesticide (same season) | ❌ EXCLUDE |
| Fertilizer / Pesticide (prior years, lagged) | ⚠️ MAYBE — test predictive value |
| Production, Area, yield_calc | ❌ EXCLUDE — target components |
| Yield | 🎯 TARGET |
