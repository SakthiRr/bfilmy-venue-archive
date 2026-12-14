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

## Findings

1. The venue matcher matches the observed BFilmy naming variants for all six configured venues, including the Kalpana Kavundampalayam label and both Dharapuram labels.
2. The later diagnostic run recorded all-language rows for the selected movie title and inspected venue/city labels. It found no alternative BFilmy venue labels in the configured cinema locations that explain the long `NO_DATA` periods. On 2026-08-08, Dharapuram had a Vasantha Theatre record, but no Sri Sakthi record.
3. The diagnostic run had zero daily API errors. Under the project's agreed reporting rule, the 531 `NO_DATA` venue/date rows mean no shows were recorded for those venues on those dates according to BFilmy.
4. No missing values have been filled, estimated, or replaced with data from another source. The six configured venues remain unchanged.

## Reporting interpretation

- `DATA_FOUND`: BFilmy returned one or more matching screenings for the configured venue/date.
- `NO_DATA`: BFilmy's successful daily response contained no matching screenings for the configured venue/date. In this archive, this means **no shows that day according to BFilmy**.
- API/network failure: collection failed; it must not be labelled `NO_DATA` and cannot be interpreted as a no-show day.
- Keep `NO_DATA` as a text status in the CSV; do not replace it with a numeric zero.

The collector remains manual-only, BFilmy-only, and limited to 15 venues per run.
