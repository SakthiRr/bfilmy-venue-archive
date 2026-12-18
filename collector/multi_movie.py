#!/usr/bin/env python3
"""Discover each movie's BFilmy date range and run venue reports in one workflow."""
from __future__ import annotations
import argparse
import json
import os
import subprocess
import sys
import time
from datetime import date, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from scraper import fetch_day, movie_matches, canonical_language

LOOKBACK_DAYS = 371
DEFAULT_CACHE = "/tmp/bfilmy-daily-cache"

def main() -> int:
    ap = argparse.ArgumentParser(description="Automatically date-detect and collect multiple BFilmy movies")
    ap.add_argument("--movies-file", required=True, help="UTF-8 text: Movie Name | Language, one per line")
    ap.add_argument("--venues-file", required=True, help="One venue per line")
    ap.add_argument("--max-movies", type=int, default=10)
    args = ap.parse_args()

    movie_lines = [line.strip() for line in Path(args.movies_file).read_text(encoding="utf-8").splitlines()
                   if line.strip() and not line.lstrip().startswith("#")]
    venues = [line.strip() for line in Path(args.venues_file).read_text(encoding="utf-8").splitlines()
              if line.strip() and not line.lstrip().startswith("#")]
    if not movie_lines:
        ap.error("Enter at least one movie.")
    if len(movie_lines) > args.max_movies:
        ap.error(f"Maximum {args.max_movies} movies per run; received {len(movie_lines)}.")
    if not venues:
        ap.error("Enter at least one venue.")
    if len(venues) > 15:
        ap.error(f"Maximum 15 venues per run; received {len(venues)}.")

    jobs = []
    seen = set()
    for number, line in enumerate(movie_lines, 1):
        parts = [part.strip() for part in line.split("|")]
        if len(parts) != 2 or not all(parts):
            ap.error(f"Movie line {number} must be: Movie Name | Language")
        movie, language = parts
        language = canonical_language(language)
        key = (movie.casefold(), language.casefold())
        if key in seen:
            ap.error(f"Duplicate movie/language entry: {movie} | {language}")
        seen.add(key)
        jobs.append({"movie": movie, "language": language, "first_match": None, "api_errors": []})

    today = date.today()
    # GitHub runners use UTC. Use India calendar date because this tracker is
    # collecting Indian cinema records and the user's reporting day is IST.
    try:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    except Exception:
        pass
    scan_start = today - timedelta(days=LOOKBACK_DAYS - 1)
    cache_dir = Path(os.environ.setdefault("BFILMY_CACHE_DIR", DEFAULT_CACHE))
    cache_dir.mkdir(parents=True, exist_ok=True)

    print(f"Scanning BFilmy daily records from {scan_start} through {today} "
          f"({LOOKBACK_DAYS} calendar days) to detect each movie's first available date.", flush=True)
    day = scan_start
    scanned = 0
    while day <= today:
        day_text = day.isoformat()
        _url, rows, error = fetch_day(day_text)
        scanned += 1
        if error:
            for job in jobs:
                job["api_errors"].append(day_text)
        else:
            for row in rows:
                if not isinstance(row, dict):
                    continue
                for job in jobs:
                    if movie_matches(row.get("movie"), job["movie"], job["language"]):
                        if job["first_match"] is None or day_text < job["first_match"]:
                            job["first_match"] = day_text
        if scanned % 25 == 0 or day == today:
            found = sum(1 for job in jobs if job["first_match"])
            print(f"Date scan {scanned}/{LOOKBACK_DAYS}: {day_text}; matched {found}/{len(jobs)} requested movies.", flush=True)
        time.sleep(0.15)
        day += timedelta(days=1)

    failed = []
    succeeded = []
    venue_arg = "\\n".join(venues)
    for index, job in enumerate(jobs, 1):
        movie, language = job["movie"], job["language"]
        first_match = job["first_match"]
        if not first_match:
            failed.append({"movie": movie, "language": language,
                           "reason": f"No matching BFilmy records found in the {LOOKBACK_DAYS}-day scan."})
            print(f"NO MATCH: {movie} ({language}) in the scanned BFilmy date window.", flush=True)
            continue

        # If BFilmy daily files failed before the earliest match, include the
        # full scan window so those dates remain explicitly marked API_ERROR.
        errors_before_first = [d for d in job["api_errors"] if d < first_match]
        start = scan_start.isoformat() if errors_before_first else first_match
        end = today.isoformat()
        print(f"\\n{'=' * 72}\\nMOVIE {index}/{len(jobs)}: {movie} | {language} | auto dates {start} to {end}\\n{'=' * 72}", flush=True)
        command = [
            sys.executable, "collector/scraper.py",
            "--movie", movie,
            "--language", language,
            "--url", "https://bfilmy.pages.dev/",
            "--from-date", start,
            "--to-date", end,
            "--venues", venue_arg,
        ]
        result = subprocess.run(command, check=False)
        if result.returncode:
            failed.append({"movie": movie, "language": language, "from_date": start,
                           "to_date": end, "reason": f"Collector exited with code {result.returncode}"})
            print(f"FAILED: {movie} ({language}); continuing with the next movie.", flush=True)
        else:
            succeeded.append({"movie": movie, "language": language, "from_date": start,
                              "to_date": end, "first_matching_bfilmy_date": first_match,
                              "api_errors_during_detection": len(job["api_errors"])})
            print(f"COMPLETED: {movie} ({language})", flush=True)

    summary = {
        "movies_requested": len(jobs),
        "movies_succeeded": len(succeeded),
        "movies_failed": failed,
        "movies": succeeded,
        "date_detection": {
            "method": "Earliest matching movie/language record found in BFilmy daily JSON files",
            "scan_from": scan_start.isoformat(),
            "scan_to": today.isoformat(),
            "days_scanned": scanned,
            "lookback_days": LOOKBACK_DAYS,
            "note": "This is the earliest matching date found in the scanned BFilmy data, not an inferred theatrical release date. If daily API errors occurred before the first match, the report starts at the scan boundary so those dates remain visible as API_ERROR."
        },
        "venues": venues,
        "source": "BFilmy daily JSON feed only",
    }
    Path("output/multi_movie_run_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("\\nMULTI_MOVIE_SUMMARY=" + json.dumps(summary, ensure_ascii=False), flush=True)
    return 1 if failed else 0

if __name__ == "__main__":
    raise SystemExit(main())
