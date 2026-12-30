#!/usr/bin/env python3
"""Run the Amazon Bestsellers Scraper Apify Actor from the command line.

Standard library only. Prints Amazon Best Sellers or New Releases product rows
as JSON. Use --dry-run to see the exact request, resolved targets and cost cap
without making a paid call. Local filters run after the paid fetch and never
reduce the billed row count.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ACTOR = "benthepythondev~amazon-bestsellers-scraper"
API_BASE = "https://api.apify.com/v2"
# Live Store pricing record checked 2026-12-30 (PAY_PER_EVENT, effective
# 2026-10-20T22:38:46.842Z, FREE tier). Bronze, Silver, Gold, Platinum and
# Diamond pay less; FREE is the safe cap.
# shortcut: fixed 2026-12-30 Free tier rates, refresh when the live pricing record changes.
PRICE_PER_RESULT_USD = 0.001
START_PRICE_PER_GB_USD = 0.00005
CAP_BUFFER_USD = 0.001
MAX_ITEMS_PER_CATEGORY = 100
MAX_CATEGORIES = 5000
MAX_INPUT_ITEMS = 20
DEFAULT_MAX_ITEMS = 3
MIN_MEMORY_MBYTES = 256
MAX_MEMORY_MBYTES = 1024
DEFAULT_MEMORY_MBYTES = 512
MARKETPLACES = ("com", "co.uk", "de", "fr", "it", "es", "ca", "co.jp")
LIST_TYPES = ("bestsellers", "new-releases")
LANGUAGES = ("local", "en")
DEFAULT_CATEGORY_URL = (
    "https://www.amazon.com/Best-Sellers-Electronics-Headphones-Earbuds/"
    "zgbs/electronics/172541"
)
SLUG_RE = re.compile(r"^[A-Za-z0-9_-]+(?:/\d+)?$")
CATEGORY_RE = re.compile(
    r"/(zgbs|gp/bestsellers|gp/new-releases|new-releases|bestsellers)"
    r"(?:/(?!ref=)([A-Za-z0-9_-]+))?(?:/(\d+))?"
)
LIST_FROM_PATH = {
    "bestsellers": "bestsellers",
    "zgbs": "bestsellers",
    "new-releases": "new-releases",
}


def split_list(values) -> list[str]:
    items: list[str] = []
    for value in values or []:
        for part in str(value).split(","):
            part = part.strip()
            if part:
                items.append(part)
    return items


def market_of_host(host: str) -> str | None:
    host = (host or "").lower().rstrip(".")
    return next(
        (m for m in sorted(MARKETPLACES, key=len, reverse=True)
         if host == "amazon." + m or host.endswith(".amazon." + m)),
        None,
    )


def normalize_category_url(raw_url: str) -> str | None:
    """Return the canonical Actor page URL for an Amazon Best Sellers or New Releases link."""
    value = str(raw_url or "").strip()
    if not value:
        return None
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", value):
        value = "https://" + value
    parts = urllib.parse.urlsplit(value)
    if parts.scheme not in ("http", "https"):
        return None
    host = (parts.hostname or "").lower()
    market = market_of_host(host)
    found = CATEGORY_RE.search(parts.path or "")
    if not market or not found:
        return None
    list_type = LIST_FROM_PATH[found.group(1).split("/")[-1]]
    slug = found.group(2) or ""
    node = found.group(3) or ""
    path = "/".join(part for part in (slug, node) if part)
    suffix = f"/{path}" if path else ""
    return f"https://www.amazon.{market}/gp/{list_type}{suffix}"


def parse_url_target(url: str) -> dict:
    parts = urllib.parse.urlsplit(url)
    host = (parts.hostname or "").lower()
    market = market_of_host(host)
    found = CATEGORY_RE.search(parts.path or "")
    list_type = LIST_FROM_PATH[found.group(1).split("/")[-1]]
    return {
        "kind": "url",
        "url": url,
        "marketplace": f"amazon.{market}",
        "listType": list_type,
        "slug": found.group(2) or "",
        "node": found.group(3) or "",
    }


def build_request(args: argparse.Namespace) -> tuple[dict, list[dict]]:
    marketplace = str(getattr(args, "marketplace", "com") or "com").strip().lower()
    if marketplace not in MARKETPLACES:
        raise ValueError(f"--marketplace must be one of {', '.join(MARKETPLACES)}")
    list_type = str(getattr(args, "list_type", "bestsellers") or "bestsellers").strip().lower()
    if list_type not in LIST_TYPES:
        raise ValueError("--list-type must be bestsellers or new-releases")
    language = str(getattr(args, "language", "local") or "local").strip().lower()
    if language not in LANGUAGES:
        raise ValueError("--language must be local or en")

    raw_urls = split_list(getattr(args, "category_urls", None) or [])
    raw_slugs = split_list(getattr(args, "categories", None) or [])
    urls: list[str] = []
    for raw in raw_urls:
        cleaned = normalize_category_url(raw)
        if not cleaned:
            raise ValueError(
                f"URL must be an Amazon Best Sellers or New Releases link on one of "
                f"{', '.join('amazon.' + m for m in MARKETPLACES)}: {raw}"
            )
        if cleaned not in urls:
            urls.append(cleaned)
    slugs: list[str] = []
    for raw in raw_slugs:
        slug = raw.strip("/")
        if not SLUG_RE.fullmatch(slug):
            raise ValueError(
                f"--category must be a slug such as electronics or electronics/172541: {raw}"
            )
        if slug not in slugs:
            slugs.append(slug)
    if len(urls) > MAX_INPUT_ITEMS:
        raise ValueError(f"at most {MAX_INPUT_ITEMS} category URLs per run")
    if len(slugs) > MAX_INPUT_ITEMS:
        raise ValueError(f"at most {MAX_INPUT_ITEMS} category slugs per run")
    if not urls and not slugs:
        urls = [DEFAULT_CATEGORY_URL]

    max_items = int(getattr(args, "max_items_per_category", DEFAULT_MAX_ITEMS))
    if not 1 <= max_items <= MAX_ITEMS_PER_CATEGORY:
        raise ValueError(
            f"--max-items-per-category must be between 1 and {MAX_ITEMS_PER_CATEGORY}; "
            "Amazon lists at most 100 per category"
        )
    max_categories = int(getattr(args, "max_categories", 20))
    if not 1 <= max_categories <= MAX_CATEGORIES:
        raise ValueError(
            f"--max-categories must be between 1 and {MAX_CATEGORIES}"
        )
    memory = int(getattr(args, "memory_mbytes", DEFAULT_MEMORY_MBYTES))
    if not MIN_MEMORY_MBYTES <= memory <= MAX_MEMORY_MBYTES:
        raise ValueError(
            f"--memory-mbytes must be between {MIN_MEMORY_MBYTES} and {MAX_MEMORY_MBYTES}"
        )

    # Both arrays are always sent explicitly: the schema default on categoryUrls
    # would otherwise add the Headphones & Earbuds category to every slug run.
    payload = {
        "categoryUrls": urls,
        "categories": slugs,
        "marketplace": marketplace,
        "listType": list_type,
        "maxItemsPerCategory": max_items,
        "includeSubcategories": bool(getattr(args, "include_subcategories", False)),
        "maxCategories": max_categories,
        "language": language,
        "debug": bool(getattr(args, "debug", False)),
    }
    targets = [parse_url_target(u) for u in urls]
    targets += [{
        "kind": "slug",
        "slug": slug,
        "marketplace": f"amazon.{marketplace}",
        "listType": list_type,
    } for slug in slugs]
    return payload, targets


def estimated_rows(payload: dict, targets: list[dict]) -> int:
    max_items = int(payload["maxItemsPerCategory"])
    if payload.get("includeSubcategories"):
        return int(payload["maxCategories"]) * max_items
    return len(targets) * max_items


def actor_start_events(memory_mbytes: int) -> int:
    """Actor Start bills one event per GB of memory with a minimum of one event."""
    return max(1, math.ceil(memory_mbytes / 1024))


def cost_cap(
    rows: int,
    memory_mbytes: int = DEFAULT_MEMORY_MBYTES,
    max_charge_usd: float | None = None,
) -> float:
    if max_charge_usd is not None:
        if max_charge_usd <= 0:
            raise ValueError("--max-charge-usd must be greater than 0")
        return round(max_charge_usd, 5)
    estimate = rows * PRICE_PER_RESULT_USD + (
        actor_start_events(memory_mbytes) * START_PRICE_PER_GB_USD
    )
    return round(estimate + CAP_BUFFER_USD, 5)


def _num(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return None


def _text(row: dict, keys: tuple[str, ...]) -> str:
    parts = []
    for key in keys:
        value = row.get(key)
        if value not in (None, ""):
            parts.append(str(value))
    return " ".join(parts).lower()


def local_filters(
    rows: list,
    min_rank: int | None = None,
    max_rank: int | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    min_rating: float | None = None,
    min_reviews: int | None = None,
    max_reviews: int | None = None,
    min_offers: int | None = None,
    currency: str | None = None,
    category_name: str | None = None,
    asin: str | None = None,
    contains: str | None = None,
    has_price: bool = False,
    sort: str | None = None,
    limit: int | None = None,
) -> list:
    currency_needle = (currency or "").strip().upper()
    category_needle = (category_name or "").strip().lower()
    asin_needle = (asin or "").strip().lower()
    contains_needle = (contains or "").strip().lower()
    kept = []
    for row in rows:
        if min_rank is not None:
            value = _num(row.get("rank"))
            if value is None or value < min_rank:
                continue
        if max_rank is not None:
            value = _num(row.get("rank"))
            if value is None or value > max_rank:
                continue
        if min_price is not None:
            value = _num(row.get("price"))
            if value is None or value < min_price:
                continue
        if max_price is not None:
            value = _num(row.get("price"))
            if value is None or value > max_price:
                continue
        if min_rating is not None:
            value = _num(row.get("rating"))
            if value is None or value < min_rating:
                continue
        if min_reviews is not None:
            value = _num(row.get("reviewCount"))
            if value is None or value < min_reviews:
                continue
        if max_reviews is not None:
            value = _num(row.get("reviewCount"))
            if value is None or value > max_reviews:
                continue
        if min_offers is not None:
            value = _num(row.get("numberOfOffers"))
            if value is None or value < min_offers:
                continue
        if currency_needle and str(row.get("currency") or "").strip().upper() != currency_needle:
            continue
        if category_needle and category_needle not in _text(row, ("category",)):
            continue
        if asin_needle and asin_needle not in _text(row, ("asin",)):
            continue
        if contains_needle and contains_needle not in _text(row, ("title",)):
            continue
        if has_price and _num(row.get("price")) is None:
            continue
        kept.append(row)

    if sort == "rank-asc":
        kept.sort(key=lambda r: (_num(r.get("rank")) is None, _num(r.get("rank")) or 0))
    elif sort == "price-asc":
        kept.sort(key=lambda r: (_num(r.get("price")) is None, _num(r.get("price")) or 0))
    elif sort == "price-desc":
        kept.sort(key=lambda r: (_num(r.get("price")) is None, -(_num(r.get("price")) or 0)))
    elif sort == "rating-desc":
        kept.sort(key=lambda r: (_num(r.get("rating")) is None, -(_num(r.get("rating")) or 0)))
    elif sort == "reviews-desc":
        kept.sort(key=lambda r: (_num(r.get("reviewCount")) is None,
                                 -(_num(r.get("reviewCount")) or 0)))
    if limit is not None:
        kept = kept[:limit]
    return kept


def run_request(payload: dict, cap: float, timeout: int, token: str,
                memory_mbytes: int = DEFAULT_MEMORY_MBYTES,
                base: str = API_BASE) -> list:
    query = urllib.parse.urlencode({
        "timeout": timeout,
        "maxTotalChargeUsd": cap,
        "memory": memory_mbytes,
    })
    url = f"{base}/acts/{ACTOR}/run-sync-get-dataset-items?{query}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "amazon-bestsellers-scraper-skill/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout + 60) as resp:
            body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:600]
        raise RuntimeError(f"Apify API HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Apify API request failed: {exc.reason}") from exc
    data = json.loads(body) if body.strip() else []
    if not isinstance(data, list):
        raise RuntimeError(f"unexpected Apify response: {body[:400]}")
    return data


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Run the Amazon Bestsellers Scraper Apify Actor and print JSON product rows.",
        epilog=(
            "Cost checked live 2026-12-30: $0.001 per saved product plus a "
            "$0.00005 Actor Start event per GB (minimum one event) on the Apify "
            "Free plan. Memory is 256 to 1024 MB and the CLI sends 512 MB, so one "
            "start event is billed: $0.00305 for 2 rows, $0.00405 for 3 rows, "
            "$0.10005 for 100 rows. maxItemsPerCategory applies per category. "
            "State the estimate before a paid run and keep maxTotalChargeUsd. "
            "An invalid input that reads nothing still saves and bills one "
            "no_results row. Local filters run after the paid fetch."
        ),
    )
    p.add_argument("--category-url", action="append", dest="category_urls", default=None,
                   help="Amazon Best Sellers or New Releases link on a supported marketplace; comma-separated or repeated.")
    p.add_argument("--category", action="append", dest="categories", default=None,
                   help="Category slug as in the Amazon link, for example electronics or electronics/172541; comma-separated or repeated.")
    p.add_argument("--marketplace", choices=list(MARKETPLACES), default="com",
                   help="Marketplace for slugs (default com). Links carry their own marketplace.")
    p.add_argument("--list-type", choices=list(LIST_TYPES), default="bestsellers",
                   help="List for slugs: bestsellers or new-releases (default bestsellers).")
    p.add_argument("--max-items-per-category", type=int, default=DEFAULT_MAX_ITEMS,
                   help="Ranks saved per category, 1 to 100 (default 3).")
    p.add_argument("--include-subcategories", action="store_true",
                   help="Also read the child categories each list page links to, level by level.")
    p.add_argument("--max-categories", type=int, default=20,
                   help="Upper bound of categories in a run with subcategories, start categories counted (default 20).")
    p.add_argument("--language", choices=list(LANGUAGES), default="local",
                   help="local for the marketplace language, en for Amazon's English view (default local).")
    p.add_argument("--debug", action="store_true", help="Log every request with its size and time.")
    p.add_argument("--memory-mbytes", type=int, default=DEFAULT_MEMORY_MBYTES,
                   help="Apify run memory in MB, 256 to 1024 (default 512; one start event).")
    p.add_argument("--max-charge-usd", type=float,
                   help="Explicit maxTotalChargeUsd cap. Default is worst-case Free estimate plus a $0.001 buffer.")
    p.add_argument("--timeout", type=int, default=300,
                   help="Apify run timeout in seconds (default 300).")
    p.add_argument("--dry-run", action="store_true",
                   help="Print the request body, resolved targets and cost cap without calling Apify.")
    p.add_argument("--output", default=None,
                   help="Write the returned JSON rows to this file.")
    p.add_argument("--min-rank", type=int, default=None, help="Local filter: minimum rank.")
    p.add_argument("--max-rank", type=int, default=None, help="Local filter: maximum rank.")
    p.add_argument("--min-price", type=float, default=None, help="Local filter: minimum numeric price.")
    p.add_argument("--max-price", type=float, default=None, help="Local filter: maximum numeric price.")
    p.add_argument("--min-rating", type=float, default=None, help="Local filter: minimum star rating.")
    p.add_argument("--min-reviews", type=int, default=None, help="Local filter: minimum reviewCount.")
    p.add_argument("--max-reviews", type=int, default=None, help="Local filter: maximum reviewCount.")
    p.add_argument("--min-offers", type=int, default=None, help="Local filter: minimum numberOfOffers.")
    p.add_argument("--currency", default=None, help="Local filter: exact ISO currency code, for example USD.")
    p.add_argument("--category-name", default=None,
                   help="Local filter: case-insensitive substring on the category name.")
    p.add_argument("--asin", default=None, help="Local filter: case-insensitive ASIN substring.")
    p.add_argument("--contains", default=None, help="Local filter: case-insensitive title substring.")
    p.add_argument("--has-price", action="store_true", help="Local filter: keep rows with a numeric price.")
    p.add_argument("--sort", choices=["rank-asc", "price-asc", "price-desc", "rating-desc", "reviews-desc"],
                   default=None, help="Local sort after filtering.")
    p.add_argument("--limit", type=int, default=None,
                   help="Local maximum rows to print or save after filtering and sorting.")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.limit is not None and args.limit < 1:
        print("error: --limit must be at least 1", file=sys.stderr)
        return 2
    try:
        payload, targets = build_request(args)
        rows = estimated_rows(payload, targets)
        memory = int(args.memory_mbytes)
        starts = actor_start_events(memory)
        estimate = round(
            rows * PRICE_PER_RESULT_USD + starts * START_PRICE_PER_GB_USD, 5
        )
        cap = cost_cap(rows, memory, args.max_charge_usd)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    local = {
        "min_rank": args.min_rank,
        "max_rank": args.max_rank,
        "min_price": args.min_price,
        "max_price": args.max_price,
        "min_rating": args.min_rating,
        "min_reviews": args.min_reviews,
        "max_reviews": args.max_reviews,
        "min_offers": args.min_offers,
        "currency": (args.currency or "").strip(),
        "category_name": (args.category_name or "").strip(),
        "asin": (args.asin or "").strip(),
        "contains": (args.contains or "").strip(),
        "has_price": bool(args.has_price),
        "sort": args.sort,
        "limit": args.limit,
    }

    if args.dry_run:
        out = {
            "dry_run": True,
            "actor": ACTOR,
            "body": payload,
            "targets": targets,
            "estimated_rows": rows,
            "actor_start_events": starts,
            "memory_mbytes": memory,
            "estimated_cost_usd": estimate,
            "max_total_charge_usd": cap,
            "local_filters": local,
            "note": (
                "Amazon Bestsellers Scraper pricing checked live on 2026-12-30: "
                "PAY_PER_EVENT since 2026-10-20T22:38:46.842Z, $0.001 per saved "
                "product and $0.00005 Actor Start per GB (minimum one event) on "
                "Free. Memory is 256 to 1024 MB so one start event is billed; the "
                "CLI sends 512 MB. maxItemsPerCategory applies per category (1 to "
                "100). Both categoryUrls and categories are sent explicitly because "
                "the schema default on categoryUrls would otherwise add the "
                "Headphones & Earbuds category. A run that reads nothing still "
                "saves and bills one no_results row. Worst-case Free estimate plus "
                "a $0.001 buffer is the maxTotalChargeUsd cap. Local filters run "
                "after the paid fetch."
            ),
        }
        print(json.dumps(out, indent=2))
        return 0

    token = os.environ.get("APIFY_TOKEN")
    if not token:
        print("error: set APIFY_TOKEN in the environment", file=sys.stderr)
        return 2
    try:
        data = run_request(payload, cap, args.timeout, token, memory)
        data = local_filters(
            data,
            min_rank=args.min_rank,
            max_rank=args.max_rank,
            min_price=args.min_price,
            max_price=args.max_price,
            min_rating=args.min_rating,
            min_reviews=args.min_reviews,
            max_reviews=args.max_reviews,
            min_offers=args.min_offers,
            currency=args.currency,
            category_name=args.category_name,
            asin=args.asin,
            contains=args.contains,
            has_price=args.has_price,
            sort=args.sort,
            limit=args.limit,
        )
    except (RuntimeError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    text = json.dumps(data, indent=2, ensure_ascii=False)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
        print(json.dumps({
            "rows": len(data),
            "output": args.output,
            "max_total_charge_usd": cap,
            "estimated_rows": rows,
        }))
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
