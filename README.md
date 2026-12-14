# BFilmy Venue Archive

A GitHub Actions-powered collector for **movie-specific, venue-wise daily data** from public BFilmy movie pages.

## First test: Jailer 2 Tamil

The default test is stored in `config/test_config.json`:
- Page: https://bfilmy.pages.dev/box-office/jailer-2-tamil-15-october-2026
- Venues: Sri SaKthi cinemas Tirupur; Sri SaKthi cinemas Pollachi; Sri SaKthi cinemas Erode; Umaa Rajendra cinemas Dindigul
- Date range: 2026-10-15 through 2026-11-30

## Run on GitHub (Android-friendly)

1. Open the **Actions** tab.
2. Select **BFilmy Venue Extractor**.
3. Tap **Run workflow**.
4. Enter a movie, its BFilmy page URL, venue names (one per line), and date range. Defaults run the Jailer 2 test.
5. Download the report and diagnostics from the run's **Artifacts** section. Successful runs also commit files under `output/`.

## Data integrity

- `DATA_FOUND`: a matching venue/date record with at least one metric was extracted.
- `CONFIRMED_ZERO`: the source explicitly reports a zero metric for that matching record.
- `NO_DATA`: no matching record was identified. This does **not** prove zero shows.
- The collector never silently converts missing data into zero.

## Important limitation

BFilmy's live network/page schema has not yet been independently verified. This first collector captures JSON network responses and rendered page text, then conservatively matches common venue/date/metric field names. Review `captured_responses.json`, `page_text.txt`, and `run_summary.json` before treating a report as complete. If the first run does not match records, the diagnostics are the evidence needed to build a precise BFilmy-specific adapter.

## Output

Each run creates `output/<movie-slug>/<run-id>/` containing:
- `venue_daily_report.csv` — one row per requested venue per calendar date
- `venue_daily_report.txt` — readable report
- `run_summary.json` — counts and warnings
- `captured_responses.json` — captured JSON responses
- `page_text.txt` — visible page text

## Structure

```
collector/scraper.py
config/test_config.json
.github/workflows/venue_extractor.yml
requirements.txt
output/
```
