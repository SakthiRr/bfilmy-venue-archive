# Jana Nayagan Tamil — BFilmy NO_DATA audit

Audit source: the completed manual run at `output/jananayagantamil/20261214T230352Z/`, including its `source_venue_diagnostics.json`.
Only the saved BFilmy API response-derived files from that run were used. No third-party cinema or ticketing source was consulted.

## Run integrity
- Requested dates: 2026-07-23 through 2026-12-01 (132 calendar days).
- Daily API errors: 0.
- Requested venue/date rows: 792 (6 venues × 132 days).
- Matching screening records: 1,639.
- DATA_FOUND venue/date rows: 261.
- NO_DATA venue/date rows: 531.
- `NO_DATA` remains a literal status in the CSV. Under the project's agreed reporting rule, it means no shows were recorded for that venue on that date in BFilmy's successful daily response.

## BFilmy source venue labels actually matched

| Configured venue | BFilmy API venue label(s) | Matched screening records | First matched date | Last matched date |
|---|---|---:|---|---|
| Sri Sakthi Cinemas Multiplex Tirupur | Sri Sakthi Cinemas Multiplex: Tirupur | 459 | 2026-07-23 | 2026-11-04 |
| Sri Sakthi Cinemas Erode | Sri Sakthi Cinemas: Erode | 368 | 2026-07-23 | 2026-11-04 |
| Sri Sakthi Cinemas Pollachi | Sri Sakthi Cinemas, Pollachi | 291 | 2026-07-23 | 2026-11-04 |
| Sri Sakthi Cinemas Dharapuram | Sri Sakthi Cinemas, Dharapuram; Sri Sakthi Cinemas SVR, Dharapuram | 197 | 2026-07-23 | 2026-08-26 |
| Sri Sakthi Cinemas Kavundampalayam | Sri Sakthi Kalpana Cinemas: Kavundampalayam | 117 | 2026-07-23 | 2026-08-13 |
| Zeon Cinemas Gobichettipalayam | Zeon Cinemas: Gobichettipalayam | 207 | 2026-07-23 | 2026-09-03 |

## Exact NO_DATA date ranges in this run

| Configured venue | Dates with no matching BFilmy screening record |
|---|---|
| Tirupur | 2026-09-21–2026-10-29; 2026-11-05–2026-12-01 |
| Erode | 2026-09-04–2026-10-29; 2026-11-05–2026-12-01 |
| Pollachi | 2026-08-08; 2026-09-04–2026-10-29; 2026-11-05–2026-12-01 |
| Dharapuram | 2026-08-08; 2026-08-24; 2026-08-27–2026-12-01 |
| Kavundampalayam | 2026-08-14–2026-12-01 |
| Gobichettipalayam | 2026-09-04–2026-12-01 |

## Findings and limits

1. The current conservative venue matcher already matches the observed BFilmy naming variants for all six configured venues, including the Kalpana Kavundampalayam label and both Dharapuram labels. The 531 gaps are therefore not explained by a simple punctuation or brand-name mismatch in this saved run.
2. The gaps are contiguous for long periods and the daily fetch log reports zero API errors. This is consistent with the API returning no matching movie/venue rows for those dates, but the saved run does not preserve the complete raw API payloads. It cannot prove whether BFilmy omitted those records upstream or whether an unobserved naming variant exists on a missing date.
3. No missing values have been filled, estimated, or interpreted as zero.
4. Do not change the six configured venue names or widen matching rules based only on these gaps. A future diagnostic should inspect the raw BFilmy `data` rows for selected gap dates and compare the movie/venue/city fields before adding any alias.
5. The current collector records API record counts and matches, but not all raw rows. Retaining a compact per-day list of raw BFilmy movie/venue/city labels would make future NO_DATA diagnosis conclusive without storing unrelated full payloads.

## Reporting interpretation

- `DATA_FOUND`: BFilmy returned one or more matching screenings for the configured venue/date.
- `NO_DATA`: BFilmy's successful daily response contained no matching screenings for the configured venue/date. In this archive, this means **no shows that day according to BFilmy**.
- API/network failure: collection failed; it must not be labelled `NO_DATA` and cannot be interpreted as a no-show day.
- Keep `NO_DATA` as a text status in the CSV; do not replace it with a numeric zero.

The collector remains manual-only, BFilmy-only, and limited to 15 venues per run.
