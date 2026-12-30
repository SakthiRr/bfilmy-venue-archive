#!/usr/bin/env python3
"""Collect multiple BFilmy movies over one shared, user-editable date range."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

from scraper import canonical_language

DEFAULT_VENUES = [
    "Sri Sakthi Cinemas Multiplex Tirupur",
    "Sri Sakthi Cinemas Erode",
    "Sri Sakthi Cinemas Pollachi",
    "Sri Sakthi Cinemas Dharapuram",
    "Sri Sakthi Cinemas Kavundampalayam",
    "Zeon Cinemas Gobichettipalayam",
]


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Collect multiple movies using one common date range and editable venue list."
    )
    ap.add_argument("--movies-file", required=True, help="Movie Name | Language, one per line")
    ap.add_argument("--venues-file", required=True, help="One venue per line")
    ap.add_argument("--from-date", required=True, help="Common start date YYYY-MM-DD")
    ap.add_argument("--to-date", required=True, help="Common end date YYYY-MM-DD")
    ap.add_argument("--max-movies", type=int, default=15)
    args = ap.parse_args()

    try:
        start_date = date.fromisoformat(args.from_date)
        end_date = date.fromisoformat(args.to_date)
    except ValueError as exc:
        ap.error(f"Dates must use YYYY-MM-DD format: {exc}")
    if end_date < start_date:
        ap.error("End date cannot be earlier than start date.")

    movie_lines = [
        line.strip()
        for line in Path(args.movies_file).read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    venues = [
        line.strip()
        for line in Path(args.venues_file).read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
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
        jobs.append({"movie": movie, "language": language})

    failed = []
    succeeded = []
    venue_arg = r"\\n".join(venues)

    for index, job in enumerate(jobs, 1):
        movie, language = job["movie"], job["language"]
        print(
            f"\\n{'=' * 72}\\n"
            f"MOVIE {index}/{len(jobs)}: {movie} | {language} | "
            f"{start_date.isoformat()} to {end_date.isoformat()}\\n"
            f"{'=' * 72}",
            flush=True,
        )
        command = [
            sys.executable,
            "collector/scraper.py",
            "--movie", movie,
            "--language", language,
            "--url", "https://bfilmy.pages.dev/",
            "--from-date", start_date.isoformat(),
            "--to-date", end_date.isoformat(),
            "--venues", venue_arg,
        ]
        result = subprocess.run(command, check=False)
        if result.returncode:
            failed.append({
                "movie": movie,
                "language": language,
                "from_date": start_date.isoformat(),
                "to_date": end_date.isoformat(),
                "reason": f"Collector exited with code {result.returncode}",
            })
            print(f"FAILED: {movie} ({language}); continuing with the next movie.", flush=True)
        else:
            succeeded.append({
                "movie": movie,
                "language": language,
                "from_date": start_date.isoformat(),
                "to_date": end_date.isoformat(),
            })
            print(f"COMPLETED: {movie} ({language})", flush=True)

    summary = {
        "movies_requested": len(jobs),
        "movies_succeeded": len(succeeded),
        "movies_failed": failed,
        "movies": succeeded,
        "common_date_range": {
            "from": start_date.isoformat(),
            "to": end_date.isoformat(),
        },
        "venues": venues,
        "source": "BFilmy daily JSON feed only",
    }
    Path("output/multi_movie_run_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print("\\nMULTI_MOVIE_SUMMARY=" + json.dumps(summary, ensure_ascii=False), flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
