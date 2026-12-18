# BFilmy Venue Archive

A GitHub Actions-powered collector for **movie-specific, venue-wise daily screening data** from BFilmy's public daily JSON feed.

## First test: Jailer 2 Tamil

The initial movie entry is stored in `config/movies.json`. Each movie has its own `id`, title, release date, collection start/end dates, BFilmy page URL, and venue list.
- Movie page: https://bfilmy.pages.dev/box-office/jailer-2-tamil-15-october-2026
- Venues: Sri SaKthi cinemas Tirupur; Sri SaKthi cinemas Pollachi; Sri SaKthi cinemas Erode; Umaa Rajendra cinemas Dindigul
- Date range: 2026-10-15 through 2026-11-30

## Data source and collection

The collector requests one daily JSON file per calendar date from:
`https://bfilmyapi2026.pages.dev/daily/data/YYYY/MM-DD_finaldetailed.json`

It filters screening records by both the base movie title and the selected language. Each run records one language only; language variants are never combined. The GitHub Actions form accepts an optional language override. If left blank, the movie's configured language is used. Language-specific BFilmy page URLs are selected from the movie registry. If a language has no configured page URL for that movie, the collector stops with a clear error rather than silently using another language's page. Language names are case-insensitive. The venue mapping accounts for BFilmy naming variants such as `Sri Sakthi Cinemas Multiplex: Tirupur`.

## Calculations

- **Shows:** number of matching screening/session records.
- **Admits:** sum of `sold` across matching screenings.
- **Gross:** sum of screening `gross`.
- **Occupancy:** total sold tickets divided by total seats, multiplied by 100.
- Source occupancy text is retained in the audit data but not used for the calculation: the captured sample returned `0%` even where sold seats were non-zero.

## Source policy

BFilmy is the sole source of truth. Do not fill gaps, validate missing dates, or replace values using BookMyShow or any other external source. Under this project's reporting rule, if a successful BFilmy daily response contains no matching screening record for a configured venue, that venue had **no shows recorded for that date**. Keep the status as `NO_DATA`; do not turn it into a numeric zero or fabricate admits or gross.

## Data integrity

- `DATA_FOUND`: one or more matching screening records were returned.
- `NO_DATA`: the daily BFilmy response was successfully collected, but contained no matching screening records for that venue. For this archive, this means **no shows that day according to BFilmy**. The CSV retains the literal `NO_DATA` status rather than writing a numeric zero.
- `API_ERROR`: the daily response could not be collected or was unavailable. This is a collection failure, not a no-show result; the venue/date row is labelled `API_ERROR` and the failure is recorded in `errors.json` and `daily_api_log.json`.

## Collection mode

Collection is **manual only**. No scheduled or automatic runs are configured. Start a run whenever you want from GitHub Actions using **Run workflow** and enter the movie ID from `config/movies.json`. Each successful run stores a separate dated report folder and commits it to the repository. No cron or scheduled trigger is configured. BFilmy remains the only data source.

## Run on GitHub (Android-friendly)

1. Open the **Actions** tab.
2. Select **BFilmy Venue Extractor**.
3. Tap **Run workflow**.
4. Enter the movie ID from `config/movies.json`. Optionally enter a language (for example, Tamil or Hindi); leave it blank to use the configured default. The collector selects the matching language-specific BFilmy page URL, then applies the language filter.
5. Review the report artifact and the committed files under `output/`.

## Output files

Each run creates `output/<movie-slug>/<language>/<run-id>/` containing:
- `venue_daily_report.csv` — one row per requested venue per date, including the selected language.
- `matched_screenings.json` — every matched screening with source venue, session, seats, sold and gross.
- `daily_api_log.json` — API request status and record counts for each date.
- `source_venue_diagnostics.json` — all-language rows for the selected base movie title, grouped by exact BFilmy movie, venue, city and chain labels. Only the selected language is included in the sales report.
- `errors.json` — failed or unavailable daily API requests.
- `run_summary.json` — totals, aggregation rules and warnings.

## Project structure

```
collector/scraper.py
config/movies.json
.github/workflows/venue_extractor.yml
requirements.txt
output/
```

The collector uses Python's standard library; no browser or paid API key is required.


## Multi-movie collection (automatic dates)

Use **Actions → BFilmy Multi-Movie Venue Extractor → Run workflow** to collect several movies in one manual run. Enter movie titles and languages only; no movie page URLs or date ranges are required.

Enter one movie per line in this format:

```text
Movie Name | Language
```

Example:

```text
King | Hindi
Jana Nayagan | Tamil
Ramayana | Hindi
Ramayana | Tamil
```

- Up to 10 movie/language entries per workflow run.
- The workflow scans BFilmy daily JSON files for the previous 371 calendar days and detects the earliest date containing a matching title and language.
- The report runs from that first matching BFilmy date through the current India date.
- This is the earliest matching date in BFilmy's available daily records, not a guessed theatrical release date.
- If an API error occurs before the first matching record, the report includes the scan boundary so those dates remain visible as `API_ERROR`.
- Daily API responses are cached during date discovery and reused by each movie collector, avoiding repeated downloads for multiple titles.
- Leave the venues input blank to use the six saved Sri Sakthi/Zeon venues, or enter up to 15 custom venue names, one per line.
- Each movie/language gets its own dated report folder under `output/<movie>/<language>/`.
- If one movie fails or has no matching records in the scan window, the runner continues with the remaining movies and marks the workflow failed so the issue is visible.
- BFilmy's daily JSON feed remains the only data source. No page URL copying, external source substitution, or scheduled runs are used.
