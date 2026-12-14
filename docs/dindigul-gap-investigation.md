# Dindigul BFilmy gap investigation

## Scope

- Movie: Jailer 2 Tamil
- Venue: Umaa Rajendra Cinemas, Dindigul
- BFilmy archive window: 2026-10-15 to 2026-11-30
- BFilmy extractor result: DATA_FOUND through 2026-11-05; NO_DATA from 2026-11-06 through 2026-11-30.
- Daily API requests all succeeded. NO_DATA means no matching BFilmy screening record was returned; it is not a confirmed zero.

## Independent showtime cross-check

BookMyShow's venue page for 2026-11-05 displays Jailer 2 (Tamil, 2D) with showtimes across the following dates shown on the page: 2026-11-06 through 2026-11-11. This is independent evidence that the film was listed at the venue after the last date found by the BFilmy collector.

Sources:
- https://in.bookmyshow.com/cinemas/gaya/umaa-rajendra-cinemas-4k-rgb-laser-dolby-atmos/buytickets/URCL/20261105
- https://in.bookmyshow.com/cinemas/indore/umaa-rajendra-cinemas-4k-rgb-laser-dolby-atmos/buytickets/URCL/20261104

A BookMyShow venue page for 2026-11-20 shows other titles (including O.M Operation Mole, Appakutty, AOT, and Ramayana) and does not show Jailer 2 in the displayed listing:
- https://in.bookmyshow.com/cinemas/raisinghnagar/umaa-rajendra-cinemas-4k-rgb-laser-dolby-atmos/buytickets/URCL/20261120

## Findings and interpretation

1. **2026-11-06 to 2026-11-11: confirmed BFilmy source gap.** BookMyShow lists Jailer 2 Tamil at Umaa Rajendra during this period, while the BFilmy daily feed returned no matching venue/movie records.
2. **2026-11-12 to 2026-11-19: unresolved.** The sources checked so far do not establish whether Jailer 2 continued screening on each date.
3. **2026-11-20 to 2026-11-30: not confirmed as zero.** The checked BookMyShow 2026-11-20 page does not show Jailer 2 in its displayed listing, but this is not proof of no shows on every date in the interval.

BookMyShow showtime listings do not provide BFilmy's sold tickets, gross, or occupancy. Do not estimate or backfill those metrics from showtime availability.

## Archive handling

Keep the original BFilmy report values unchanged. Preserve the 25 rows as NO_DATA in the raw report and attach this audit note as external cross-check evidence. Do not convert any of these dates to zero gross, zero admits, or zero shows.

For a future schema improvement, distinguish:
- DATA_FOUND: BFilmy returned matching screening records.
- NO_DATA: BFilmy returned no matching record; cause unknown.
- SOURCE_GAP_CONFIRMED: an independent dated source confirms a screening, but BFilmy has no corresponding record.
- CONFIRMED_ZERO: only use when a reliable source explicitly confirms no screenings.

No sales figures have been inferred from BookMyShow.