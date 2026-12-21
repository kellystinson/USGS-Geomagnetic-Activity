# USGS Geomagnetic Activity — October 2026 Analysis

**Research question:** How does short-term geomagnetic variability differ among low-, middle-, and high-latitude observatories?

**Dataset:** 2026-10-01 00:00 UTC through 2026-10-31 23:59 UTC; `DataType=adjusted`; 1-minute station-timestamp records.

## Verified data inventory

- 133,920 total records, 0 duplicate station/timestamp pairs.
- Each of BOU, BRW and SJG has 44,640 unique minute timestamps, covering the 31-day month.
- Timestamp completeness does **not** mean every recorded X/Y/Z/F value is present.

| Station | Valid X | Valid Y | Valid Z | Valid F | Four components complete |
|---|---:|---:|---:|---:|---:|
| BOU | 42,245 (94.63%) | 42,348 (94.87%) | 42,257 (94.66%) | 41,803 (93.64%) | 41,708 |
| BRW | 42,338 (94.84%) | 42,424 (95.04%) | 42,341 (94.85%) | 41,884 (93.83%) | 41,717 |
| SJG | 42,902 (96.11%) | 42,935 (96.18%) | 42,885 (96.07%) | 42,411 (95.01%) | 42,265 |

## Daily ranges: preliminary descriptive results

Daily range = daily maximum minus daily minimum; all nT. The median is more robust than the average to extreme event days.

| Station | Median daily X | Mean daily X | Median daily Y | Median daily Z |
|---|---:|---:|---:|---:|
| BOU | 52.62 | 59.59 | 61.91 | 18.04 |
| BRW | 623.83 | 755.97 | 337.94 | 300.21 |
| SJG | 39.59 | 52.00 | 43.06 | 25.83 |

- Barrow median daily X range is 11.9× Boulder and 15.8× San Juan.
- October 10 Barrow daily X range: 3,567.72 nT. NOAA reports G3 onset at 17:58 UTC on this date.
- Exploratory IQR outlier flags on daily X ranges: see `tables/daily_range_statistics.csv`. These are **not** automatically removed.

## Consecutive-minute vector-change comparison (matched timestamps)

At each station, |ΔB| = √[(ΔX)² + (ΔY)² + (ΔZ)²], evaluated only for two consecutive minutes with all three components available. We then keep only timestamps valid simultaneously at all three stations.

- Matched valid station minutes: 41,467.

| Station | Median | Mean | 95th percentile | 99th percentile |
|---|---:|---:|---:|---:|
| BOU | 0.40 | 0.66 | 1.93 | 4.25 |
| BRW | 5.83 | 13.02 | 45.85 | 116.35 |
| SJG | 0.19 | 0.29 | 0.75 | 1.66 |

## F consistency and data quality

Recorded F is returned by USGS as its own element; vector-calculated F = √(X²+Y²+Z²). Small differences can arise from independent sensors and processing. The >10 nT threshold is **exploratory**, not an official error criterion.

| Station | Four-component comparisons | Discrepancies >10 nT | Maximum absolute difference |
|---|---:|---:|---:|
| BOU | 41,708 | 0 | 1.74 nT |
| BRW | 41,717 | 0 | 2.82 nT |
| SJG | 42,265 | 55 | 688.83 nT |

- San Juan flags by day: **Oct 14: 37; Oct 15: 15; Oct 21: 3**.
- On Oct 14 at 23:38 UTC, recorded F differs from vector-calculated F by about 688.83 nT.
- San Juan also has some abrupt X/Y/Z vector changes in the Oct 14–15 window; this affected window needs source-level verification. It would be incorrect to assume the other three components are error-free.
- The original dataset is retained. In the provisional F screen, a timestamp is eligible only when X/Y/Z/F are all present and their difference is ≤10 nT.
- San Juan mean daily raw-F range: 62.46 nT; F screen: 36.06 nT. This is a **sensitivity comparison**, not a verified cleaned dataset.

## External comparison and limitations

- NOAA confirmed that the geomagnetic field reached **G3** levels on **Oct 10 at 17:58 UTC**, around the time Barrow recorded particularly large fluctuations.
- NOAA reported **G1** conditions on **Oct 21** and active conditions on **Oct 22–23**; Barrow also exhibited elevated daily X ranges during that interval.
- Correspondence in time supports a plausible physical interpretation, but NOAA planetary G-scale activity is not a quality-control certificate for individual station measurements.
- Thirty-one daily measurements are serially dependent; a one-month convenience sample does not establish long-term event probabilities or causal relationships.
- Data are USGS **adjusted** (preliminary) measurements; confirm suspicious observations against later quasi-definitive/definitive data if available.
- Daily ranges are sensitive to isolated extreme observations and variable per-day measurement coverage. This is why median daily range, IQR flags, matched-minute change, and F consistency are shown together.

## NOAA / USGS references

- NOAA Oct 10 G3 advisory: https://swpc-drupal.woc.noaa.gov/news/strong-g3-geomagnetic-storms-expected-10-oct-2026
- NOAA Oct 19–25 retrospective: https://www.ngdc.noaa.gov/stp/space-weather/swpc-products/weekly_reports/PRFs_of_SGD/2026/10/prf2669.pdf
- USGS data types and quality: https://www.usgs.gov/tools/geomag-plots
- USGS adjusted-data paper: https://www.usgs.gov/publications/adjusted-geomagnetic-data-theoretical-basis-and-validation

## Reproduction

From a folder containing `october_2026.csv` and `analyze_october.py`:
```bash
python3 -m pip install pandas numpy matplotlib
python3 analyze_october.py --input october_2026.csv --output analysis_out
```
All tables and charts in this package were generated by this script, without modifying `october_2026.csv`.
