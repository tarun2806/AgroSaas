# 04 — Plant Disease (PlantVillage) Analysis Report

**Variant analyzed:** `color` (original RGB). `grayscale` and `segmented` are derived copies of the same images — analyzed via inventory, not re-scanned.
**Script:** `scripts/analyze_plant_disease.py`

## Inventory

- Image files in `color/`: **54,305** across **38 classes**
- Valid images: **54,305** | Corrupt/unreadable/non-image: **0**
- Total size: 0.85 GB
- Formats: {'JPEG': 54304, 'PNG': 1} | Modes: {'RGB': 54304, 'RGBA': 1}
- Width range: [256, 256] px | Height range: [256, 256] px
- Class imbalance ratio (max/min): **36.23**

## Class distribution

| Class | Images | % |
|---|---|---|
| `Orange___Haunglongbing_(Citrus_greening)` | 5,507 | 10.141% |
| `Tomato___Tomato_Yellow_Leaf_Curl_Virus` | 5,357 | 9.865% |
| `Soybean___healthy` | 5,090 | 9.373% |
| `Peach___Bacterial_spot` | 2,297 | 4.23% |
| `Tomato___Bacterial_spot` | 2,127 | 3.917% |
| `Tomato___Late_blight` | 1,909 | 3.515% |
| `Squash___Powdery_mildew` | 1,835 | 3.379% |
| `Tomato___Septoria_leaf_spot` | 1,771 | 3.261% |
| `Tomato___Spider_mites Two-spotted_spider_mite` | 1,676 | 3.086% |
| `Apple___healthy` | 1,645 | 3.029% |
| `Tomato___healthy` | 1,591 | 2.93% |
| `Blueberry___healthy` | 1,502 | 2.766% |
| `Pepper,_bell___healthy` | 1,478 | 2.722% |
| `Tomato___Target_Spot` | 1,404 | 2.585% |
| `Grape___Esca_(Black_Measles)` | 1,383 | 2.547% |
| `Corn_(maize)___Common_rust_` | 1,192 | 2.195% |
| `Grape___Black_rot` | 1,180 | 2.173% |
| `Corn_(maize)___healthy` | 1,162 | 2.14% |
| `Strawberry___Leaf_scorch` | 1,109 | 2.042% |
| `Grape___Leaf_blight_(Isariopsis_Leaf_Spot)` | 1,076 | 1.981% |
| `Cherry_(including_sour)___Powdery_mildew` | 1,052 | 1.937% |
| `Potato___Early_blight` | 1,000 | 1.841% |
| `Potato___Late_blight` | 1,000 | 1.841% |
| `Tomato___Early_blight` | 1,000 | 1.841% |
| `Pepper,_bell___Bacterial_spot` | 997 | 1.836% |
| `Corn_(maize)___Northern_Leaf_Blight` | 985 | 1.814% |
| `Tomato___Leaf_Mold` | 952 | 1.753% |
| `Cherry_(including_sour)___healthy` | 854 | 1.573% |
| `Apple___Apple_scab` | 630 | 1.16% |
| `Apple___Black_rot` | 621 | 1.144% |
| `Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot` | 513 | 0.945% |
| `Strawberry___healthy` | 456 | 0.84% |
| `Grape___healthy` | 423 | 0.779% |
| `Tomato___Tomato_mosaic_virus` | 373 | 0.687% |
| `Raspberry___healthy` | 371 | 0.683% |
| `Peach___healthy` | 360 | 0.663% |
| `Apple___Cedar_apple_rust` | 275 | 0.506% |
| `Potato___healthy` | 152 | 0.28% |

## Duplicate analysis

- Exact-duplicate groups (MD5): **21** groups, **21** extra copies.
- Groups spanning multiple classes (same image labelled differently — a known PlantVillage issue): **0**.
- Full group list: `datasets/processed/plant_disease/duplicate_groups.csv`.
- **Split implication:** duplicate groups MUST stay in the same partition; cross-class duplicates mean the same leaf photo appears under two labels — these groups should be quarantined or assigned to a single canonical class before training (decision deferred to model phase, documented here).

## Figures

- `figures/plant_disease/class_distribution.png`
- `figures/plant_disease/dimension_distribution.png`
- `figures/plant_disease/class_samples_grid.png` (4 random samples/class)
