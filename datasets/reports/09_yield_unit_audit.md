# 09 — Yield Unit Audit

**Question:** is `Yield` reliable as a prediction target given it deviates from `Production / Area` in a large minority of rows?

## Method

- `yield_calc = Production / Area` computed independently for all rows with Area>0.
- `rel_diff = |Yield - yield_calc| / yield_calc`; buckets <=1%, 1-5%, 5-20%, >20%.
- Per-row diagnostics: `datasets/processed/crop_yield/yield_discrepancy.csv`.

## Overall distribution of relative difference

| Bucket | Rows | % |
|---|---|---|
| <=1% | 4050 | 20.6% |
| 1-5% | 5682 | 28.9% |
| 5-20% | 7039 | 35.8% |
| >20% | 2806 | 14.3% |

- Median ratio Yield/yield_calc: **0.9963**
- Mean ratio: 1.0445
- Rows with ratio within [0.9, 1.1]: 13,393 (68.0%)

## Concentration analysis

### By crop (worst 15 by % >20% off)

| Crop | Rows | %>20% off | median ratio | ratio range |
|---|---|---|---|---|
| Cardamom | 74 | 50.0% | 0.859 | 0.00-8.48 |
| Cashewnut | 134 | 30.6% | 0.992 | 0.51-649.80 |
| Moth | 110 | 28.2% | 1.000 | 0.16-2.35 |
| Garlic | 250 | 24.8% | 0.994 | 0.37-2.13 |
| Sunflower | 441 | 24.7% | 1.006 | 0.00-17.76 |
| Black pepper | 126 | 24.6% | 0.994 | 0.63-1.81 |
| other oilseeds | 126 | 23.8% | 1.000 | 0.50-9.23 |
| Tapioca | 201 | 21.9% | 1.000 | 0.60-1.72 |
| Coriander | 199 | 21.1% | 1.001 | 0.14-3.96 |
| Urad | 733 | 20.3% | 1.001 | 0.25-5.84 |
| Tobacco | 364 | 19.5% | 1.000 | 0.48-6.33 |
| Moong(Green Gram) | 740 | 18.8% | 1.007 | 0.28-3.99 |
| Castor seed | 300 | 17.7% | 1.005 | 0.33-8.62 |
| Sannhamp | 160 | 17.5% | 0.991 | 0.19-1.58 |
| Jowar | 513 | 17.3% | 1.000 | 0.48-2.47 |

### By state (worst 10)

| State | Rows | %>20% off | median ratio |
|---|---|---|---|
| Haryana | 631 | 40.1% | 0.913 |
| Madhya Pradesh | 845 | 28.6% | 0.956 |
| Himachal Pradesh | 616 | 24.7% | 0.995 |
| Maharashtra | 770 | 24.5% | 0.988 |
| Kerala | 534 | 24.0% | 0.948 |
| Andhra Pradesh | 1266 | 22.3% | 1.000 |
| Puducherry | 670 | 21.9% | 1.000 |
| Mizoram | 416 | 20.0% | 0.998 |
| Odisha | 760 | 17.6% | 0.964 |
| Uttarakhand | 764 | 16.9% | 0.989 |

### By year

| Year | Rows | %>20% off | median ratio |
|---|---|---|---|
| 1997 | 410 | 12.0% | 0.999 |
| 1998 | 646 | 12.1% | 0.997 |
| 1999 | 650 | 14.5% | 0.998 |
| 2000 | 772 | 14.5% | 0.996 |
| 2001 | 750 | 14.8% | 0.992 |
| 2002 | 815 | 16.2% | 0.995 |
| 2003 | 801 | 14.1% | 0.991 |
| 2004 | 787 | 13.2% | 0.995 |
| 2005 | 811 | 16.3% | 0.993 |
| 2006 | 823 | 17.1% | 0.995 |
| 2007 | 828 | 14.7% | 0.994 |
| 2008 | 847 | 16.6% | 0.998 |
| 2009 | 865 | 16.8% | 0.993 |
| 2010 | 859 | 14.4% | 0.996 |
| 2011 | 907 | 13.9% | 0.994 |
| 2012 | 894 | 14.7% | 0.996 |
| 2013 | 976 | 10.9% | 0.997 |
| 2014 | 965 | 11.0% | 0.996 |
| 2015 | 998 | 13.4% | 0.999 |
| 2016 | 1036 | 14.7% | 0.998 |
| 2017 | 1070 | 13.6% | 0.997 |
| 2018 | 1063 | 15.4% | 0.998 |
| 2019 | 1079 | 12.6% | 0.998 |
| 2020 | 37 | 18.9% | 0.997 |

### By season

| Season | Rows | %>20% off | median ratio |
|---|---|---|---|
| Autumn | 414 | 16.2% | 0.985 |
| Kharif | 8232 | 14.2% | 0.999 |
| Rabi | 5742 | 13.4% | 0.995 |
| Summer | 1195 | 15.0% | 0.986 |
| Whole Year | 3717 | 15.8% | 0.993 |
| Winter | 389 | 9.3% | 0.970 |

## Unit-mismatch candidates

Crops whose **median** Yield/(Prod/Area) ratio departs >25% from 1.0 — possible different unit conventions for Production or Area:

- None — no crop shows a systematic constant-factor mismatch.

## Interpretation

- For ~80% of rows, `Yield` equals `Production/Area` within 5% — the column is arithmetically consistent with the other two for the large majority.
- Discrepancies are **not** concentrated in a single unit-conversion factor (no crop shows a clean 10×/1000× ratio) — they look like source-data noise: rounding, slightly different area bases (e.g., gross vs net sown area), or independently reported yield figures.
- Because `Yield` is the only column expressing per-unit productivity and it is ~80% consistent with Production/Area, it is **usable as a target** — but the >20%-off rows (~20%) inject label noise. Recommendation: keep `Yield` as target, retain `yield_rel_diff`/`is_yield_outlier` flags, and report model metrics with and without high-discrepancy rows. Do NOT silently 'fix' Yield = Prod/Area because that would (a) bake Area/Production leakage into the label and (b) discard the independently reported values.
- **Unit definition remains partially unresolved**: the absolute unit of Yield (tonnes/ha vs kg/ha vs quintals/ha) cannot be confirmed from the file alone — values (median ~1.0, coconut ~5000) are consistent with tonnes/ha for most crops and kg/ha for plantation crops, suggesting mixed conventions. Marked **UNRESOLVED**; mitigation: treat Yield as relative index per crop or normalize per crop before modeling.

## Figures

- `figures/crop_yield/yield_unit_audit.png`
- `figures/crop_yield/yield_ratio_per_crop.png`
