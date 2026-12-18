#!/usr/bin/env python3
"""BFilmy daily API collector for movie/venue/date advance-sales archives."""
from __future__ import annotations
import argparse, csv, hashlib, json, re, sys, time, unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from urllib.parse import urlparse

API_ROOT = "https://bfilmyapi2026.pages.dev/daily/data"
def norm(value):
    value = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", value)
def calendar_days(start, end):
    a, b = date.fromisoformat(start), date.fromisoformat(end)
    if b < a or (b-a).days > 370:
        raise ValueError("Invalid date range: maximum 371 calendar days")
    while a <= b:
        yield a.isoformat()
        a += timedelta(days=1)
def fetch_day(day, attempts=3):
    dt = date.fromisoformat(day)
    url = f"{API_ROOT}/{dt.year}/{dt:%m-%d}_finaldetailed.json"
    cache_dir = Path(__import__("os").environ.get("BFILMY_CACHE_DIR", ""))
    cache_file = cache_dir / f"{day}.json" if str(cache_dir) not in {"", "."} else None
    if cache_file and cache_file.exists():
        try:
            cached = json.loads(cache_file.read_text(encoding="utf-8"))
            # Discovery makes one quick attempt per date. If a date with an
            # error falls inside a movie's final report range, retry it using
            # the normal collector retry policy.
            if not cached.get("error") or attempts == 1:
                return cached["url"], cached.get("rows", []), cached.get("error")
        except (OSError, KeyError, json.JSONDecodeError):
            pass
    req = Request(url, headers={"User-Agent":"BFilmy-Venue-Archive/1.0","Accept":"application/json"})
    error = "UNKNOWN_ERROR"
    for attempt in range(attempts):
        try:
            with urlopen(req, timeout=45) as response:
                payload = json.loads(response.read().decode("utf-8"))
                rows = payload.get("data") if isinstance(payload, dict) else None
                if not isinstance(rows, list):
                    raise ValueError("API JSON did not contain a data array")
                error = None
                break
        except HTTPError as exc:
            # A daily file may be published late; retry 404 briefly before
            # classifying it as an upstream missing-file error.
            error = f"HTTP_{exc.code}"
        except (URLError, TimeoutError, json.JSONDecodeError, ValueError) as exc:
            error = f"{type(exc).__name__}: {exc}"
        if attempt < attempts - 1:
            delay = (5 * (attempt + 1)) if error == "HTTP_404" else (2 * (attempt + 1))
            time.sleep(delay)
    if cache_file:
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(json.dumps({"url": url, "rows": rows if error is None else [], "error": error}),
                              encoding="utf-8")
    return url, rows if error is None else [], error
LANGUAGES = ("Tamil", "Hindi", "Telugu", "Kannada", "Malayalam", "Punjabi", "Bengali", "Bhojpuri", "Marathi", "Gujarati", "English")
def canonical_language(value):
    raw = str(value or "").strip()
    return next((item for item in LANGUAGES if item.lower() == raw.lower()), raw)
def split_movie_language(value, fallback=""):
    raw = str(value or "").strip()
    # BFilmy daily API titles can include format/language metadata,
    # e.g. "Parasakthi [2D | Tamil]".
    bracketed = re.match(r"^(.*?)\s*\[([^\]]+)\]\s*$", raw)
    if bracketed:
        metadata = bracketed.group(2).strip()
        for language in sorted(LANGUAGES, key=len, reverse=True):
            if re.search(rf"(?:^|[|,/;\s]){re.escape(language)}\s*$", metadata, re.IGNORECASE):
                return bracketed.group(1).strip(), language
    for language in sorted(LANGUAGES, key=len, reverse=True):
        if raw.lower().endswith(language.lower()):
            return raw[:-len(language)].strip(" -_:"), language
    return raw, canonical_language(fallback)
def movie_title_matches(value, requested):
    # Match the base title regardless of language for diagnostics only.
    title, _ = split_movie_language(requested)
    return bool(norm(title)) and norm(value).startswith(norm(title))
def movie_matches(value, requested, language):
    source_title, source_language = split_movie_language(value)
    requested_title, _ = split_movie_language(requested)
    return norm(source_title).startswith(norm(requested_title)) and source_language.lower() == language.lower()
def venue_matches(row, requested):
    venue = norm(row.get("venue", ""))
    city = norm(row.get("city", ""))
    target = norm(requested)
    # Explicit BFilmy naming variants observed in the captured daily API.
    rules = [
        (("srisakthi", "tirupur"), "srisakthi", "tirupur"),
        (("srisakthi", "pollachi"), "srisakthi", "pollachi"),
        (("srisakthi", "erode"), "srisakthi", "erode"),
        (("umaarajendra", "dindigul"), "umaarajendra", "dindigul"),
    ]
    for target_tokens, source_brand, source_city in rules:
        if all(t in target for t in target_tokens):
            return source_brand in venue and source_city in city
    # Conservative fallback: all distinctive target tokens must occur in venue/city.
    tokens = [t for t in re.findall(r"[a-z0-9]+", requested.lower())
              if t not in {"cinema","cinemas","multiplex","theatre","theater"}]
    combined = venue + city
    return bool(tokens) and all(norm(t) in combined for t in tokens)
def as_number(value):
    try:
        if value is None or isinstance(value, bool): return None
        return float(value)
    except (TypeError, ValueError):
        return None
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/test_config.json")
    ap.add_argument("--movie-id", help="Select a movie from config/movies.json")
    ap.add_argument("--language", help="Language to collect (overrides the movie's configured default)")
    ap.add_argument("--movie"); ap.add_argument("--url"); ap.add_argument("--venues")
    ap.add_argument("--from-date"); ap.add_argument("--to-date"); ap.add_argument("--output-dir", default="output")
    args = ap.parse_args()
    # GitHub Actions text inputs can contain accidental leading/trailing spaces.
    for field in ("movie_id", "movie", "language", "url", "from_date", "to_date", "venues"):
        value = getattr(args, field)
        if isinstance(value, str):
            setattr(args, field, value.strip())
    cfg = json.loads(Path(args.config).read_text()) if Path(args.config).exists() else {}
    registry = {"movies": []}
    registry_path = Path("config/movies.json")
    if args.movie_id:
        if not registry_path.exists():
            ap.error("config/movies.json was not found")
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
        matches = [item for item in registry.get("movies", []) if str(item.get("id", "")).strip() == args.movie_id]
        if len(matches) == 1:
            cfg = matches[0]
        elif not all([args.language, args.url, args.from_date, args.to_date, args.venues]):
            ap.error(
                f"Movie ID '{args.movie_id}' is not registered. For a new movie, provide "
                "language, BFilmy page URL, from date, end date and venues; movie name may be inferred from the URL."
            )
        else:
            # An unregistered ID plus complete manual inputs is a new movie run.
            cfg = {}
    if not args.movie_id:
        missing = [
            name for name, value in (
                ("language", args.language), ("BFilmy page URL", args.url),
                ("from date", args.from_date), ("to date", args.to_date),
                ("venues", args.venues)
            ) if not value
        ]
        if missing:
            ap.error("For a new movie, provide: " + ", ".join(missing))
    configured_movie = args.movie or cfg.get("movie")
    if not configured_movie and args.url:
        slug = urlparse(args.url).path.rstrip("/").split("/")[-1]
        slug = re.sub(r"-\d{1,2}-[a-z]+-\d{4}$", "", slug, flags=re.IGNORECASE)
        language_suffix = re.escape((args.language or "").strip())
        if language_suffix:
            slug = re.sub(rf"-{language_suffix}$", "", slug, flags=re.IGNORECASE)
        configured_movie = slug.replace("-", " ").strip()
    _, inferred_language = split_movie_language(configured_movie)
    language = canonical_language(args.language or cfg.get("language") or inferred_language)
    if not language:
        ap.error("A language is required: set it in config/movies.json or pass --language")
    movie, _ = split_movie_language(configured_movie)
    language_pages = cfg.get("language_pages", {})
    if language_pages and language not in language_pages and not args.url:
        ap.error(f"No BFilmy page URL configured for language '{language}' on movie '{movie}'")
    page_url = args.url or language_pages.get(language) or cfg.get("url")
    venues = [x.strip() for x in (args.venues.replace("\\n", "\n").splitlines() if args.venues else cfg.get("venues", [])) if x.strip()]
    start, end = args.from_date or cfg.get("from_date"), args.to_date or cfg.get("to_date")
    release_date = cfg.get("release_date")
    if not all([movie, page_url, venues, start, end]): ap.error("movie, language-specific BFilmy URL, venues, from-date and to-date are required")
    try:
        date.fromisoformat(start); date.fromisoformat(end)
        if release_date:
            date.fromisoformat(release_date)
            if date.fromisoformat(start) < date.fromisoformat(release_date):
                ap.error("from-date cannot be earlier than the movie release_date")
        if date.fromisoformat(end) < date.fromisoformat(start):
            ap.error("to-date cannot be earlier than from-date")
    except ValueError as exc:
        ap.error(f"Invalid movie date configuration: {exc}")
    parsed = urlparse(page_url)
    if parsed.scheme != "https" or parsed.hostname != "bfilmy.pages.dev": ap.error("URL must be an HTTPS bfilmy.pages.dev page")
    days = list(calendar_days(start, end))
    if len(venues) > 15: ap.error("Maximum 15 venues per run")
    out = Path(args.output_dir) / norm(movie) / norm(language) / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out.mkdir(parents=True, exist_ok=True)
    daily_summary, all_matches, errors, source_diagnostics = [], [], [], []
    for index, day in enumerate(days, 1):
        api_url, records, error = fetch_day(day)
        if error:
            errors.append({"date":day,"url":api_url,"error":error})
        matches = []
        diagnostic_labels = {}
        diagnostic_title_rows = 0
        for row in records:
            if not isinstance(row, dict) or not movie_title_matches(row.get("movie"), movie):
                continue
            diagnostic_title_rows += 1
            label = (
                str(row.get("movie") or ""),
                str(row.get("venue") or ""),
                str(row.get("city") or ""),
                str(row.get("chain") or "")
            )
            diagnostic_labels[label] = diagnostic_labels.get(label, 0) + 1
            if not movie_matches(row.get("movie"), movie, language):
                continue
            for requested in venues:
                if venue_matches(row, requested):
                    matches.append({
                        "date":day, "requested_venue":requested, "source_venue":row.get("venue"),
                        "city":row.get("city"), "movie":row.get("movie"), "language":language, "session_id":row.get("session_id"),
                        "time":row.get("time"), "audi":row.get("audi"),
                        "identifier_status":"SESSION_ID_PRESENT" if str(row.get("session_id") or "").strip() else "MISSING_SESSION_ID",
                        "screening_key":(
                            f"session:{str(row.get('session_id')).strip()}"
                            if str(row.get("session_id") or "").strip()
                            else f"fallback:{str(row.get('time') or '').strip()}:{str(row.get('audi') or '').strip()}"
                        ),
                        "source_fingerprint":hashlib.sha256(json.dumps(row,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode("utf-8")).hexdigest(),
                        "sold":as_number(row.get("sold")),
                        "gross":as_number(row.get("gross")), "total_seats":as_number(row.get("totalSeats")),
                        "source_occupancy":row.get("occupancy"), "api_url":api_url
                    })
                    break
        all_matches.extend(matches)
        source_diagnostics.append({
            "date": day,
            "api_url": api_url,
            "api_error": error,
            "requested_movie": movie,
            "title_rows_all_languages": diagnostic_title_rows,
            "source_labels": [
                {"movie": key[0], "venue": key[1], "city": key[2], "chain": key[3], "records": count}
                for key, count in sorted(diagnostic_labels.items())
            ]
        })
        daily_summary.append({"date":day,"api_url":api_url,"api_records":len(records),"matched_screenings":len(matches),"diagnostic_title_rows_all_languages":diagnostic_title_rows,"error":error})
        print(f"[{index}/{len(days)}] {day}: {len(records)} API records, {len(matches)} target screenings" + (f" ({error})" if error else ""))
        time.sleep(0.15)
    # Identifier diagnostics only: never discard or merge source rows.
    session_groups = {}
    fingerprint_groups = {}
    missing_session_id_records = 0
    for item in all_matches:
        if item["identifier_status"] == "MISSING_SESSION_ID":
            missing_session_id_records += 1
        else:
            group_key = (item["date"], item["requested_venue"], str(item["session_id"]).strip())
            session_groups.setdefault(group_key, []).append(item)
        fingerprint_groups.setdefault(item["source_fingerprint"], []).append(item)
    reused_session_ids = [
        {"date": key[0], "requested_venue": key[1], "session_id": key[2],
         "records": len(items), "times": sorted({str(x.get("time") or "") for x in items})}
        for key, items in session_groups.items() if len(items) > 1
    ]
    exact_duplicate_source_groups = [
        {"fingerprint": key, "records": len(items),
         "date": items[0]["date"], "requested_venue": items[0]["requested_venue"],
         "time": items[0].get("time"), "audi": items[0].get("audi")}
        for key, items in fingerprint_groups.items() if len(items) > 1
    ]
    identifier_diagnostics = {
        "matched_records": len(all_matches),
        "session_id_present_records": len(all_matches) - missing_session_id_records,
        "missing_session_id_records": missing_session_id_records,
        "reused_session_id_groups": reused_session_ids,
        "exact_duplicate_source_groups": exact_duplicate_source_groups,
        "note": "Diagnostics only. No source records are removed, merged, or excluded from totals."
    }
    (out/"screening_identifier_diagnostics.json").write_text(
        json.dumps(identifier_diagnostics,ensure_ascii=False,indent=2),encoding="utf-8"
    )
    report = []
    api_error_dates = {item["date"] for item in errors}
    for venue in venues:
        for day in days:
            rows = [r for r in all_matches if r["requested_venue"] == venue and r["date"] == day]
            if rows:
                sold_values = [r["sold"] for r in rows if r["sold"] is not None]
                gross_values = [r["gross"] for r in rows if r["gross"] is not None]
                seat_values = [r["total_seats"] for r in rows if r["total_seats"] is not None]
                admits = sum(sold_values) if sold_values else None
                gross = round(sum(gross_values), 2) if gross_values else None
                seats = sum(seat_values) if seat_values else None
                occupancy = round(admits / seats * 100, 2) if admits is not None and seats else None
                status = "DATA_FOUND"
            else:
                admits = gross = seats = occupancy = None
                status = "API_ERROR" if day in api_error_dates else "NO_DATA"
            report.append({"movie":movie,"language":language,"venue":venue,"date":day,"gross":gross if gross is not None else "",
                           "admits":int(admits) if admits is not None else "","shows":len(rows) if rows else "",
                           "occupancy":occupancy if occupancy is not None else "","total_seats":int(seats) if seats is not None else "",
                           "status":status})
    fields = list(report[0].keys())
    with (out/"venue_daily_report.csv").open("w",newline="",encoding="utf-8-sig") as f:
        writer=csv.DictWriter(f,fieldnames=fields); writer.writeheader(); writer.writerows(report)
    (out/"matched_screenings.json").write_text(json.dumps(all_matches,ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"source_venue_diagnostics.json").write_text(json.dumps(source_diagnostics,ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"daily_api_log.json").write_text(json.dumps(daily_summary,indent=2),encoding="utf-8")
    (out/"errors.json").write_text(json.dumps(errors,indent=2),encoding="utf-8")
    found=sum(r["status"]=="DATA_FOUND" for r in report)
    no_data=sum(r["status"]=="NO_DATA" for r in report)
    api_error_rows=sum(r["status"]=="API_ERROR" for r in report)
    summary={"movie":movie,"language":language,"page_url":page_url,"api_root":API_ROOT,"venues":venues,"release_date":release_date,"from_date":start,"to_date":end,
             "days_requested":len(days),"days_api_errors":len(errors),"api_records_matched":len(all_matches),"diagnostic_title_rows_all_languages":sum(d["title_rows_all_languages"] for d in source_diagnostics),
             "session_id_present_records":len(all_matches)-missing_session_id_records,"missing_session_id_records":missing_session_id_records,
             "reused_session_id_groups":len(reused_session_ids),"exact_duplicate_source_groups":len(exact_duplicate_source_groups),
             "report_rows":len(report),"data_found":found,"no_data":no_data,"api_error_rows":api_error_rows,
             "aggregation":{"shows":"number of matching screening records","admits":"sum of sold tickets",
                            "gross":"sum of screening gross","occupancy":"sum sold / sum totalSeats * 100",
                            "note":"The source occupancy text was not used because captured records showed 0% despite non-zero sold seats."},
             "status_rules":{"DATA_FOUND":"BFilmy returned matching screenings for the selected movie and language.","NO_DATA":"Successful BFilmy response contained no matching screenings; no shows recorded for that venue/date.","API_ERROR":"The daily API request failed; this is not a no-show result."}}
    (out/"run_summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    print(json.dumps(summary,indent=2)); print("REPORT_DIR="+str(out))
    return 0
if __name__=="__main__": sys.exit(main())
