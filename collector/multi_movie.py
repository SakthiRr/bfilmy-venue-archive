#!/usr/bin/env python3
"""Run the existing BFilmy venue collector for several movies in one manual workflow."""
from __future__ import annotations
import argparse
import subprocess
import sys
from pathlib import Path
from datetime import date

def main() -> int:
    ap = argparse.ArgumentParser(description="Multi-movie BFilmy venue archive runner")
    ap.add_argument("--movies-file", required=True, help="UTF-8 text: Movie | Language | From date | To date, one per line")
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
        if len(parts) != 4 or not all(parts):
            ap.error(f"Movie line {number} must be: Movie Name | Language | YYYY-MM-DD | YYYY-MM-DD")
        movie, language, start, end = parts
        try:
            start_date, end_date = date.fromisoformat(start), date.fromisoformat(end)
        except ValueError:
            ap.error(f"Movie line {number} has an invalid date; use YYYY-MM-DD.")
        if end_date < start_date or (end_date - start_date).days > 370:
            ap.error(f"Movie line {number} has an invalid range; maximum 371 calendar days.")
        key = (movie.casefold(), language.casefold())
        if key in seen:
            ap.error(f"Duplicate movie/language entry: {movie} | {language}")
        seen.add(key)
        jobs.append((movie, language, start, end))

    venue_arg = "\\n".join(venues)
    failed = []
    for index, (movie, language, start, end) in enumerate(jobs, 1):
        print(f"\\n{'=' * 72}\\nMOVIE {index}/{len(jobs)}: {movie} | {language} | {start} to {end}\\n{'=' * 72}", flush=True)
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
            failed.append({"movie": movie, "language": language, "exit_code": result.returncode})
            print(f"FAILED: {movie} ({language}); continuing with the next movie.", flush=True)
        else:
            print(f"COMPLETED: {movie} ({language})", flush=True)

    summary = {
        "movies_requested": len(jobs),
        "movies_succeeded": len(jobs) - len(failed),
        "movies_failed": failed,
        "venues": venues,
        "source": "BFilmy daily JSON feed only",
    }
    import json
    Path("output/multi_movie_run_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("\\nMULTI_MOVIE_SUMMARY=" + json.dumps(summary, ensure_ascii=False), flush=True)
    return 1 if failed else 0

if __name__ == "__main__":
    raise SystemExit(main())
