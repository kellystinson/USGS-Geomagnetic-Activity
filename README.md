# USGS Geomagnetic Activity Analysis

## Project Overview

This project collects, stores, and analyzes geomagnetic field measurements from three USGS observatories at different latitudes:

- Barrow (BRW), Alaska
- Boulder (BOU), Colorado
- San Juan (SJG), Puerto Rico

The objective is to investigate short-term changes in Earth's magnetic field and compare geomagnetic activity across different latitudes.

The project was developed as part of the Computing Technology and Software Development bachelor's degree program at Valencia College.
## Project Presentation

The final project presentation includes an overview of the
application, research methodology, statistical findings,
and a demonstration of the implementation.

<div align="center">

[![Watch the USGS Geomagnetic Activity Analysis presentation](https://img.youtube.com/vi/EGuEReUJCRs/hqdefault.jpg)](https://youtu.be/EGuEReUJCRs)

[Watch the full presentation on YouTube](https://youtu.be/EGuEReUJCRs)

</div>


## Project Components

| Component     | Description                                                                          |
| ------------- | ------------------------------------------------------------------------------------ |
| `collector/`  | C# application that retrieves hourly batches of one-minute geomagnetic measurements. |
| `backfill/`   | C# application that recovers missing historical measurements.                        |
| `analysis/`   | Python scripts, statistical tables, charts, and research findings.                   |
| `data/`       | Original exported datasets used for analysis.                                        |
| `deployment/` | Systemd service and timer configurations for automated collection.                   |

## Technologies Used

- C# and .NET 10
- USGS Geomagnetism API
- JSON
- SQLite and SQL
- Python, pandas, NumPy, and Matplotlib
- Ubuntu Linux
- DigitalOcean
- systemd
- Git and GitHub

## Data Collection

The collector:

1. Calculates the most recently completed UTC hour.
2. Requests X, Y, Z, and F measurements at one-minute intervals.
3. Deserializes and validates API responses.
4. Stores measurements in SQLite using transactions.
5. Prevents duplicate records using a composite primary key.
6. Preserves missing measurements as NULL values.

The original deployment used a systemd timer to run the collector automatically every hour.

The backfill application was developed to recover historical observations and fill gaps identified in the collected data.

## Database Structure

The SQLite database contains a table named `GeomagReadings`.

| Column       | Description                    |
| ------------ | ------------------------------ |
| StationCode  | Observatory identifier         |
| TimestampUtc | UTC measurement timestamp      |
| DataType     | USGS data classification       |
| X            | Magnetic field X component     |
| Y            | Magnetic field Y component     |
| Z            | Magnetic field Z component     |
| F            | Total magnetic field intensity |

The composite primary key consists of `StationCode`, `TimestampUtc`, and `DataType`.

The live SQLite database is excluded from version control.

## Datasets

- `data/geomagnetic_sample_2026-10-18.csv` — 4,320 timestamped records.
- `data/october_2026.csv` — 133,920 records used in the final October analysis.

Original source values and missing measurements are preserved in the exported datasets.

## Building the C# Applications

Requires the .NET 10 SDK.

From the repository root:

```bash
dotnet build collector/usgs-geomag-collector.csproj
dotnet build backfill/usgs-geomag-backfill.csproj
```

## Running the Collector

```bash
dotnet run --project collector/usgs-geomag-collector.csproj
```

The collector creates or opens `geomag.db` in the current working directory.

An alternative database location can be specified using the `GEOMAG_DB_PATH` environment variable.

## Running the Backfill Application

```bash
dotnet run --project backfill/usgs-geomag-backfill.csproj
```

The backfill application requires an existing, initialized SQLite database. Its configured date range reflects the historical recovery performed during the original project.

Review the date range in `backfill/Program.cs` before running it for a different period.

## Reproducing the Python Analysis

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r analysis/requirements.txt

python analysis/analyze_october.py \
    --input data/october_2026.csv \
    --output analysis/regenerated
```

The analysis generates statistical tables, charts, data quality assessments, and a results report without modifying the original dataset.

## Research Findings

The analysis examines:

- Daily magnetic field variability across observatories.
- Differences in geomagnetic activity by latitude.
- Minute-to-minute magnetic field changes.
- Geomagnetic storm activity.
- Data completeness and potential measurement inconsistencies.

Detailed methodology, findings, and limitations are available in [Analysis Results](analysis/RESULTS.md).

The original charts and statistical tables are available in the `analysis/figures/` and `analysis/tables/` directories.

## Technical Challenges

- Handling incomplete API responses and missing measurements.
- Recovering gaps in historical data.
- Preventing duplicate database records.
- Maintaining automated hourly collection.
- Investigating potential measurement inconsistencies.
- Ensuring reproducible statistical analysis.

## Deployment

The original Ubuntu deployment configuration is preserved in `deployment/systemd/`.

Review installation paths, database location, and service account permissions before deploying to another server.

## Project Validation

- Both C# applications compile successfully with .NET 10.
- The Python analysis was reproduced using the original October dataset.
- Regenerated statistical tables matched the original tables exactly.
- The archived SQLite database passed its integrity check.

## Data Source

U.S. Geological Survey (USGS), Geomagnetism Program.

https://www.usgs.gov/programs/geomagnetism

## Author

Kelly Stinson
