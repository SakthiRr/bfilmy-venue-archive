# BFilmy Venue Archive

A GitHub Actions-powered collector for **movie-specific, venue-wise daily screening data** from BFilmy's public daily JSON feed.

## First test: Jailer 2 Tamil

Defaults are stored in `config/test_config.json`:
- Movie page: https://bfilmy.pages.dev/box-office/jailer-2-tamil-15-october-2026
- Venues: Sri SaKthi cinemas Tirupur; Sri SaKthi cinemas Pollachi; Sri SaKthi cinemas Erode; Umaa Rajendra cinemas Dindigul
- Date range: 2026-10-15 through 2026-11-30

## Data source and collection

The collector requests one daily JSON file per calendar date from:
`https://bfilmyapi2026.pages.dev/daily/data/YYYY/MM-DD_finaldetailed.json`

It filters screening records to the requested movie's Tamil version and maps the four test venues using their names and city fields. The venue mapping accounts for BFilmy naming variants such as `Sri Sakthi Cinemas Multiplex: Tirupur`.

## Calculations

- **Shows:** number of matching screening/session records.
- **Admits:** sum of `sold` across matching screenings.
- **Gross:** sum of screening `gross`.
- **Occupancy:** total sold tickets divided by total seats, multiplied by 100.
- Source occupancy text is retained in the audit data but not used for the calculation: the captured sample returned `0%` even where sold seats were non-zero.

## Data integrity

- `DATA_FOUND`: one or more matching screening records were returned.
- `NO_DATA`: no matching screening records were returned. This does **not** prove zero shows.
- A date with a failed or missing API response is recorded in `errors.json` and `daily_api_log.json`; it is not converted to zero.

## Automated daily collection

GitHub Actions is scheduled to run daily at 02:30 UTC. Scheduled runs collect the previous UTC calendar day for the movie and venues in `config/test_config.json` (currently the Jailer 2 Tamil four-venue test). Manual runs still support any movie, BFilmy page, venues, and date range through **Run workflow**. Each successful run stores a separate dated report folder and commits it to the repository.

This is the first automation stage, not yet the complete all-movie archive: new movies and venue sets still need to be added/configured deliberately. BFilmy remains the only data source. `NO_DATA` is never treated as confirmed zero.

## Run on GitHub (Android-friendly)

1. Open the **Actions** tab.
2. Select **BFilmy Venue Extractor**.
3. Tap **Run workflow**.
4. Enter the movie, its BFilmy page URL, venue names (one per line), and date range. Defaults run the Jailer 2 test.
5. Review the report artifact and the committed files under `output/`.

## Output files

Each run creates `output/<movie-slug>/<run-id>/` containing:
- `venue_daily_report.csv` — one row per requested venue per date.
- `matched_screenings.json` — every matched screening with source venue, session, seats, sold and gross.
- `daily_api_log.json` — API request status and record counts for each date.
- `errors.json` — failed or unavailable daily API requests.
- `run_summary.json` — totals, aggregation rules and warnings.

## Project structure

```
collector/scraper.py
config/test_config.json
.github/workflows/venue_extractor.yml
requirements.txt
output/
```

The collector uses Python's standard library; no browser or paid API key is required.
