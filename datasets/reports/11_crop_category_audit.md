# 11 — Crop Category Audit (55 labels)

**Source:** `datasets/processed/crop_yield/crop_category_summary.csv`
**Rule applied:** labels were classified by meaning, not merged or removed.
Nothing was renamed or dropped — this report only recommends.

## Classification

### A. Clear aggregate / residual categories — RECOMMEND EXCLUDE from crop-level modeling

These are not single crops; they pool multiple crops, so their "yield" mixes
incomparable units and their features are not interpretable per-crop.

| Label | Records | Why aggregate |
|---|---|---|
| `Oilseeds total` | 29 | Explicit total row — double-counts oilseed crops below it |
| `Other  Rabi pulses` | 355 | Residual bucket of unlisted rabi pulses |
| `Other Kharif pulses` | 382 | Residual bucket of unlisted kharif pulses |
| `Other Summer Pulses` | 10 | Residual bucket (also tiny — 10 rows) |
| `Other Cereals` | 146 | Residual bucket of cereals |
| `other oilseeds` | 126 | Residual bucket (lowercase 'o' — inconsistent casing vs `Oilseeds total`) |

**Recommendation:** exclude all six from model training and from per-crop
reporting. Optionally keep them in a separate "aggregates" analysis slice.
Risk of keeping: they are not crops a farmer selects; they leak cross-crop
totals and distort per-crop metrics.

### B. Ambiguous / needs owner decision

| Label | Records | Issue |
|---|---|---|
| `Mesta` | 210 | Ambary/hemp — a real crop but very minor; verify it isn't itself a residual |
| `Sannhamp` | 160 | Sun-hemp — real crop, minor |
| `Khesari` | 75 | Pigweed — real crop, very minor (75 rows) |
| `Moth` | 110 | Mat bean — real crop, minor |
| `Niger seed` | 192 | Real oilseed, minor |
| `Cashewnut` | 134 | Plantation crop — yield units differ wildly from field crops (see report 09) |
| `Cardamom` | 74 | Plantation crop — same unit concern, tiny count |
| `Guar seed` | 63 | Real crop, arid-region, tiny count |
| `Tapioca` | 201 | Cassava — real crop |
| `Cowpea(Lobia)` | 134 | Real crop, formatting inconsistent (`(` no space) |
| `Moong(Green Gram)` | 740 | Real crop — same parenthesis formatting issue |
| `Peas & beans (Pulses)` | 369 | **Ambiguous** — reads like a group label ("peas & beans") rather than one crop; possibly an aggregate of peas+beans. Flag for owner decision. |
| `Sweet potato` vs `Potato` | 273 / 628 | Distinct crops — keep both, but ensure model doesn't conflate |
| `Arhar/Tur` | 508 | Same crop (pigeon pea) under two names — consistent within file, keep as-is |
| `Cotton(lint)` | 476 | Lint-only weight — yield units differ from seed cotton; document |
| `Rapeseed &Mustard` | 528 | Two crops joined by `&` — borderline aggregate; likely reported jointly by source. Keep but flag. |
| `Dry chillies` | 419 | Chillies — real crop |
| `Small millets` | 485 | **Borderline aggregate** — 'millets' plural may pool several millet species (Ragi listed separately). Flag. |
| `Gram` | 490 | = chickpea; distinct from `Chana`? Only one gram label exists — fine |

### C. Standard field crops — KEEP

Rice, Wheat, Maize, Jowar, Bajra, Ragi, Barley, Oats(n/a), Potato, Onion,
Tomato(n/a in this set), Groundnut, Soyabean, Sunflower, Sesamum, Linseed,
Safflower, Castor seed, Turmeric, Ginger, Garlic, Coriander, Banana,
Coconut, Arecanut, Black pepper, Jute, Sugarcane, Tobacco, Masoor, Urad,
Moong(Green Gram), Horse-gram, Arhar/Tur, Peas & beans (see B), etc. — the
bulk of the 55 labels are legitimate individual crops.

## Naming-consistency issues (verified, not auto-fixed)

- Mixed casing: `other oilseeds` (lowercase) vs `Oilseeds total`.
- Inconsistent parenthesis spacing: `Cotton(lint)`, `Moong(Green Gram)`,
  `Cowpea(Lobia)` vs `Peas & beans (Pulses)` (spaced).
- `Rapeseed &Mustard` missing space after `&`.
- `Soyabean` vs common spelling `Soybean`.
- These are cosmetic; a canonical-name mapping can be applied at feature
  engineering time without touching raw data.

## Summary recommendation

| Action | Labels | Count |
|---|---|---|
| Exclude (aggregates) | Oilseeds total, Other Rabi/Kharif/Summer pulses, Other Cereals, other oilseeds | 6 |
| Owner decision needed | Peas & beans (Pulses), Small millets, Rapeseed &Mustard | 3 |
| Keep (incl. minor crops) | remaining 46 | 46 |

Records affected by exclusion: ~1,048 rows (~5.3% of dataset) — small enough
that exclusion is cheap and improves label quality.
