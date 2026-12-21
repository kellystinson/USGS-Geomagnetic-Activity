# October 2026 USGS Geomagnetic Activity — Reproducible Analysis

This package contains the October 2026 one-minute adjusted USGS geomagnetic dataset, Python analysis script, descriptive statistical tables, and presentation-ready PNG charts.

## Files

- `../data/october_2026.csv`: original exported records, preserved unchanged.
- `analyze_october.py`: validates the input, calculates statistics and flags, generates charts and reports.
- `RESULTS.md`: concise analysis narrative, methodology, results, limitations, NOAA / USGS references.
- `tables/data_quality_by_station.csv`: record and component completeness by observatory.
- `tables/daily_ranges.csv`: daily X/Y/Z/F ranges, counts, and provisional F-screened ranges.
- `tables/daily_range_statistics.csv`: means, medians, SD, quartiles, IQR fences, review dates.
- `tables/matched_minute_vector_changes.csv`: mean, median, 95th/99th percentile changes for valid consecutive minutes shared across all three stations.
- `tables/F_discrepancy_flags_over_10nT.csv`: 55 review-flagged SJG records.

## Figures

1. `01_daily_X_ranges.png` — October daily X ranges, with NOAA event annotations.
2. `02_component_ranges.png` — mean daily ranges of X/Y/Z and provisionally quality-screened F.
3. `03_daily_X_boxplot.png` — distribution and exploratory IQR flags.
4. `04_oct10_barrows_15min.png` — 15-minute variability compared with NOAA's reported 17:58 UTC G3 onset.
5. `05_san_juan_F_discrepancy.png` — recorded versus vector-calculated F on Oct 14–15.
6. `06_matched_vector_changes.png` — median and 95th-percentile one-minute vector changes on matched available timestamps.
7. `07_data_completeness.png` — component-level non-null coverage percentages.

## Run the analysis

```bash
python3 -m venv .venv

source .venv/bin/activate

python -m pip install -r analysis/requirements.txt

python analysis/analyze_october.py \
    --input data/october_2026.csv \
    --output analysis/regenerated
```

Reproduced files will be placed under `regenerated/figures`, `regenerated/tables`, and `regenerated/RESULTS.md`.

## Interpretation rules

- Preserve the original source values: **no record deletion or database modification**.
- Treat daily IQR outliers as **review flags**, not automatic exclusions. Natural geomagnetic storms are part of the research subject.
- `|recorded F - calculated F| > 10 nT` is a **provisional consistency screen**, not an official USGS rejection threshold.
- The quality-screened F comparison requires all four components present; it should not be described as the definitive cleaned dataset.
- Matched consecutive-minute comparisons use _exactly the same UTC timestamps_ at all observatories, with non-null vector components at both consecutive minutes.
- Changes in the vector magnitude `|ΔB|` describe X/Y/Z differences, not changes in total scalar F or NOAA's Kp index.
- NOAA planetary storm warnings are an _external contextual comparison_; they cannot verify the quality of any individual USGS data point.
- The source data is **adjusted** and provisional; any suspicious instrument behavior should be checked against source quality metadata or later definitive products.

All field strengths and changes are in nanoteslas (nT), timestamps in UTC.
