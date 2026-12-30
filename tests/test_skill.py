"""Offline tests for the Amazon Bestsellers Scraper agent skill package."""
from __future__ import annotations

import contextlib
import io
import json
import os
import re
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / "skills" / "amazon-bestsellers-scraper"
SKILL_MD = SKILL_DIR / "SKILL.md"
SCRIPT = SKILL_DIR / "scripts" / "query_amazon_bestsellers.py"
ACTOR_URL = "https://apify.com/benthepythondev/amazon-bestsellers-scraper"
MCP_URL = "https://mcp.apify.com/?tools=benthepythondev/amazon-bestsellers-scraper"
STANDBY_URL = "https://benthepythondev--amazon-bestsellers-scraper.apify.actor"
EXAMPLES = SKILL_DIR / "examples"
DEFAULT_HEADPHONES = (
    "https://www.amazon.com/Best-Sellers-Electronics-Headphones-Earbuds/"
    "zgbs/electronics/172541"
)

sys.path.insert(0, str(SKILL_DIR / "scripts"))
sys.path.insert(0, str(ROOT / "scripts"))
import query_amazon_bestsellers as q  # noqa: E402
import generate_snapshot as gs  # noqa: E402

REQUIRED_FIELDS = (
    "rank", "asin", "title", "url", "image", "price", "priceText", "currency",
    "numberOfOffers", "rating", "reviewCount", "category", "categoryId",
    "categoryUrl", "parentCategoryUrl", "listType", "marketplace", "position",
    "name", "thumbnail", "scrapedAt",
)


class FrontmatterTests(unittest.TestCase):
    def setUp(self):
        self.text = SKILL_MD.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n(.*)$", self.text, re.S)
        self.assertIsNotNone(m, "SKILL.md must start with YAML frontmatter")
        self.front = m.group(1)
        self.meta = {}
        for line in self.front.splitlines():
            key, _, value = line.partition(":")
            self.meta[key.strip()] = value.strip()
        self.body = m.group(2)

    def test_name_format(self):
        self.assertEqual(self.meta.get("name"), "amazon-bestsellers-scraper")
        self.assertRegex(self.meta["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
        self.assertLessEqual(len(self.meta["name"]), 64)
        self.assertEqual(SKILL_DIR.name, self.meta["name"])

    def test_description(self):
        desc = self.meta.get("description", "")
        self.assertTrue(20 <= len(desc) <= 1024, len(desc))
        self.assertNotIn(": ", desc, "unquoted YAML plain scalar cannot contain ': '")
        self.assertNotIn("\u2014", desc)
        self.assertNotIn("\u2013", desc)
        for word in ("amazon", "best sellers", "new releases", "asin", "rank",
                     "price", "marketplace", "maxTotalChargeUsd", "JSON", "100"):
            self.assertIn(word.lower(), desc.lower(), word)

    def test_frontmatter_is_yaml_safe(self):
        try:
            import yaml
        except ImportError:
            return
        meta = yaml.safe_load(self.front)
        self.assertEqual(meta["name"], "amazon-bestsellers-scraper")
        self.assertEqual(meta["license"], "MIT")
        self.assertTrue(meta["description"])

    def test_license(self):
        self.assertEqual(self.meta.get("license"), "MIT")
        self.assertIn("MIT License", (ROOT / "LICENSE").read_text(encoding="utf-8"))

    def test_progressive_disclosure(self):
        self.assertLess(len(self.text.splitlines()), 220)
        for ref in (
            "references/actor-inputs.md",
            "references/output-fields.md",
            "references/amazon-notes.md",
            "examples/real-sample-output.json",
            "examples/input-headphones-top3.json",
            "examples/input-electronics-slug.json",
            "examples/input-electronics-new-releases.json",
            "examples/input-electronics-subcategories.json",
            "examples/input-de-kitchen.json",
        ):
            self.assertIn(ref, self.body)

    def test_public_prose_hygiene(self):
        for path in [
            SKILL_MD,
            ROOT / "README.md",
            ROOT / "llms.txt",
            ROOT / "schema.jsonld",
            SKILL_DIR / "references" / "actor-inputs.md",
            SKILL_DIR / "references" / "output-fields.md",
            SKILL_DIR / "references" / "amazon-notes.md",
        ]:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("\u2014", text, f"em dash in {path.name}")
            self.assertNotIn("\u2013", text, f"en dash in {path.name}")
            lower = text.lower()
            for bad in ("benthepythondev.github.io", "checkout.stripe.com",
                        "buy.stripe.com", "gumroad", "rapidapi", "paypal",
                        "api.market", "whop.com", "lemonsqueezy", "paddle.com",
                        "mcpize", "zyla", "apilayer", "listingrail", "apihub"):
                self.assertNotIn(bad, lower, f"{bad} in {path.name}")
            for invisible in ("\u200b", "\u200c", "\u200d", "\ufeff"):
                self.assertNotIn(invisible, text, f"invisible char in {path.name}")

    def test_attribution_and_cost(self):
        combined = "\n".join((
            self.text,
            (ROOT / "README.md").read_text(encoding="utf-8"),
            (SKILL_DIR / "references" / "actor-inputs.md").read_text(encoding="utf-8"),
        ))
        for needle in (
            ACTOR_URL, MCP_URL, STANDBY_URL, "ctlIcVonNrSQZPr7M", "1.0.8",
            "GcdtsbBL51emEq3HT", "0.001", "0.00005", "0.00305", "0.00405",
            "0.10005", "from $0.80 / 1,000 products",
            "2026-10-20T22:38:46.842Z", "maxTotalChargeUsd",
            "maxItemsPerCategory", "maxCategories", "includeSubcategories",
            "LIMITED_PERMISSIONS", "datasets.write", "Standby", "20 rows",
        ):
            self.assertIn(needle, combined, needle)

    def test_documented_traps(self):
        refs = (SKILL_DIR / "references" / "actor-inputs.md").read_text(encoding="utf-8")
        notes = (SKILL_DIR / "references" / "amazon-notes.md").read_text(encoding="utf-8")
        out = (SKILL_DIR / "references" / "output-fields.md").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        combined = "\n".join((self.body, refs, notes, out, readme))
        for needle in (
            "categoryUrls: []", "no_results", "charge_limit", "time_limit",
            "aborted", "PROGRESS", "SUMMARY", "categories_not_read", "notes",
            "nZtbOjyMPCVGqcZQB", "TcyoeBBupHChlCaB2", "xy1YC0aQ1AuPMT1fv",
            "cGjCbxdwaPiZuoULJ", "rjZgHvgOFNBb5Llxk", "KnMbECjvmb7i0mv1v",
            "lXgFtE1kQqq9les6m", "HhKL8y7prZWzcInvd", "k5Pu88CI09YqwCydr",
            "wzsi4cC17Uv2Z0V13", "FRUOLzbejZXSKk5IR", "gFKuX57WSUWChpdeD",
            "p6QahnE9HIKVB7vpo", "vWsPDTpSP1gNmSaIj", "wn1ba3XSlpco7bbvJ",
            "jNqGeJab5skdwfMbE", "8f1dja0U2agfMbKdz", "lwvfKBcRr46dymBks",
            "kiPlnXKDy9LUEeszt", "qzugGbcXToWR3KEQR", "bLvkKDkqsD9vrIvN2",
            "DB9BvQnUy7VgSpoI6", "datasets.write", "401", "api-token-missing",
            "robots.txt", "7,947", "PLATINUM", "DIAMOND", "512", "1024", "256",
            "100", "172541", "502394", "1077068", "281407",
            "Küche, Haushalt & Wohnen", "parentCategoryUrl", "SCRAPED",
        ):
            if needle == "SCRAPED":
                self.assertIn("scrapedAt", out)
                continue
            self.assertIn(needle, combined, needle)
        self.assertIn("does not disallow", notes)
        self.assertIn("data-client-recs-list", notes)
        self.assertIn("nextPage", notes)
        self.assertIn("no_results", out)
        self.assertIn("2 keys", out)
        self.assertIn("21", out)

    def test_output_field_table_covers_all_fields(self):
        out = (SKILL_DIR / "references" / "output-fields.md").read_text(encoding="utf-8")
        for field in REQUIRED_FIELDS:
            self.assertIn(f"`{field}`", out, field)
            self.assertIn(f"`{field}`", self.body, field)
        for needle in ("B0HJB69GJL", "B0FQFB8FMG", "B0D7FVQ1ZB", "129", "199.99",
                       "11.99", "B08HS6NF29", "Küche, Haushalt & Wohnen",
                       "EUR", "categoryUrl", "parentCategoryUrl", "scrapedAt"):
            self.assertIn(needle, out, needle)


class ScriptTests(unittest.TestCase):
    def args(self, **over):
        base = dict(
            category_urls=None, categories=None, marketplace="com",
            list_type="bestsellers", max_items_per_category=3,
            include_subcategories=False, max_categories=20, language="local",
            debug=False, memory_mbytes=512,
        )
        base.update(over)
        return type("Args", (), base)()

    def test_build_payload_default_explicit_inputs(self):
        payload, targets = q.build_request(self.args())
        self.assertEqual(payload, {
            "categoryUrls": [DEFAULT_HEADPHONES],
            "categories": [],
            "marketplace": "com",
            "listType": "bestsellers",
            "maxItemsPerCategory": 3,
            "includeSubcategories": False,
            "maxCategories": 20,
            "language": "local",
            "debug": False,
        })
        self.assertEqual(targets, [{
            "kind": "url",
            "url": DEFAULT_HEADPHONES,
            "marketplace": "amazon.com",
            "listType": "bestsellers",
            "slug": "electronics",
            "node": "172541",
        }])
        self.assertEqual(q.estimated_rows(payload, targets), 3)
        self.assertEqual(q.actor_start_events(512), 1)

    def test_build_payload_slugs_and_urls(self):
        payload, targets = q.build_request(self.args(
            categories=["electronics,beauty", "electronics/172541", "electronics", "/beauty/"],
            category_urls=[
                "amazon.co.uk/gp/bestsellers/kids",
                "https://www.amazon.de/Best-Sellers-Kueche/zgbs/kitchen#frag",
                "https://www.amazon.co.uk/gp/bestsellers/kids",
                "https://www.amazon.com/gp/new-releases/electronics?ref=nav",
            ],
            marketplace="de", list_type="new-releases",
            max_items_per_category=100, include_subcategories=True,
            max_categories=30, language="en", debug=True, memory_mbytes=1024,
        ))
        self.assertEqual(payload["categoryUrls"], [
            "https://www.amazon.co.uk/gp/bestsellers/kids",
            "https://www.amazon.de/gp/bestsellers/kitchen",
            "https://www.amazon.com/gp/new-releases/electronics",
        ])
        self.assertEqual(payload["categories"], ["electronics", "beauty", "electronics/172541"])
        self.assertEqual(payload["marketplace"], "de")
        self.assertEqual(payload["listType"], "new-releases")
        self.assertEqual(payload["maxItemsPerCategory"], 100)
        self.assertTrue(payload["includeSubcategories"])
        self.assertEqual(payload["maxCategories"], 30)
        self.assertEqual(payload["language"], "en")
        self.assertTrue(payload["debug"])
        self.assertEqual([t["kind"] for t in targets],
                         ["url", "url", "url", "slug", "slug", "slug"])
        self.assertEqual(targets[0]["marketplace"], "amazon.co.uk")
        self.assertEqual(targets[1]["listType"], "bestsellers")
        self.assertEqual(targets[2]["listType"], "new-releases")
        self.assertEqual(targets[3], {
            "kind": "slug", "slug": "electronics",
            "marketplace": "amazon.de", "listType": "new-releases",
        })
        self.assertEqual(q.estimated_rows(payload, targets), 30 * 100)

    def test_normalize_category_url(self):
        self.assertEqual(
            q.normalize_category_url("amazon.co.uk/gp/bestsellers/kids"),
            "https://www.amazon.co.uk/gp/bestsellers/kids",
        )
        self.assertEqual(
            q.normalize_category_url(
                "https://www.amazon.com/Best-Sellers-Electronics-Headphones-Earbuds/zgbs/electronics/172541"),
            "https://www.amazon.com/gp/bestsellers/electronics/172541",
        )
        self.assertEqual(
            q.normalize_category_url("https://www.amazon.co.jp/gp/new-releases/electronics?x=1#top"),
            "https://www.amazon.co.jp/gp/new-releases/electronics",
        )
        self.assertEqual(
            q.normalize_category_url("https://www.amazon.com/gp/bestsellers/"),
            "https://www.amazon.com/gp/bestsellers",
        )
        for bad in (
            "", "example.com/gp/bestsellers/electronics",
            "https://www.amazon.com/dp/B0FQFB8FMG",
            "https://www.amazon.com/gp/movers-and-shakers/electronics",
            "https://www.amazon.com/gp/product/B0FQFB8FMG",
            "ftp://www.amazon.com/gp/bestsellers/electronics",
            "https://notamazon.com/gp/bestsellers/electronics",
        ):
            self.assertIsNone(q.normalize_category_url(bad), bad)

    def test_validation_errors(self):
        cases = [
            {"marketplace": "com.mx"},
            {"list_type": "movers"},
            {"language": "fr"},
            {"categories": ["not a slug!"]},
            {"categories": ["electronics/abc"]},
            {"categories": ["electronics/172541/extra"]},
            {"categories": ["a b"]},
            {"max_items_per_category": 0},
            {"max_items_per_category": 101},
            {"max_categories": 0},
            {"max_categories": 5001},
            {"memory_mbytes": 255},
            {"memory_mbytes": 1025},
            {"category_urls": ["https://www.amazon.com/dp/B0FQFB8FMG"]},
            {"category_urls": [f"https://www.amazon.com/gp/bestsellers/c{i}" for i in range(21)]},
            {"categories": [f"cat{i}" for i in range(21)]},
        ]
        for over in cases:
            with self.assertRaises(ValueError, msg=str(over)):
                q.build_request(self.args(**over))

    def test_estimated_rows_and_cost_cap(self):
        payload, targets = q.build_request(self.args(
            categories=["electronics,beauty"], max_items_per_category=5))
        self.assertEqual(q.estimated_rows(payload, targets), 10)
        self.assertEqual(q.actor_start_events(256), 1)
        self.assertEqual(q.actor_start_events(512), 1)
        self.assertEqual(q.actor_start_events(1024), 1)
        self.assertEqual(q.cost_cap(2), 0.00305)
        self.assertEqual(q.cost_cap(3), 0.00405)
        self.assertEqual(q.cost_cap(5), 0.00605)
        self.assertEqual(q.cost_cap(100), 0.10105)
        self.assertEqual(q.cost_cap(0), 0.00105)
        self.assertEqual(q.cost_cap(3, 1024), 0.00405)
        self.assertEqual(q.cost_cap(3, 512, 0.5), 0.5)
        with self.assertRaises(ValueError):
            q.cost_cap(3, 512, 0)

    def test_dry_run_cli_default(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = q.main(["--dry-run"])
        self.assertEqual(code, 0)
        out = json.loads(buf.getvalue())
        self.assertTrue(out["dry_run"])
        self.assertEqual(out["actor"], "benthepythondev~amazon-bestsellers-scraper")
        self.assertEqual(out["body"]["categoryUrls"], [DEFAULT_HEADPHONES])
        self.assertEqual(out["body"]["categories"], [])
        self.assertEqual(out["body"]["maxItemsPerCategory"], 3)
        self.assertEqual(out["estimated_rows"], 3)
        self.assertEqual(out["actor_start_events"], 1)
        self.assertEqual(out["memory_mbytes"], 512)
        self.assertEqual(out["estimated_cost_usd"], 0.00305)
        self.assertEqual(out["max_total_charge_usd"], 0.00405)
        self.assertEqual(out["targets"][0]["node"], "172541")

    def test_dry_run_cli_complex(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = q.main([
                "--category", "electronics,beauty", "--marketplace", "de",
                "--list-type", "new-releases", "--max-items-per-category", "100",
                "--include-subcategories", "--max-categories", "30",
                "--language", "en", "--memory-mbytes", "1024",
                "--max-charge-usd", "0.5", "--debug",
                "--min-rank", "1", "--max-rank", "50", "--min-price", "10",
                "--max-price", "100", "--min-rating", "4", "--min-reviews", "100",
                "--max-reviews", "5000", "--min-offers", "2", "--currency", "usd",
                "--category-name", "electronics", "--asin", "b0", "--contains", "earbuds",
                "--has-price", "--sort", "price-asc", "--limit", "5", "--dry-run",
            ])
        self.assertEqual(code, 0)
        out = json.loads(buf.getvalue())
        self.assertEqual(out["body"]["categories"], ["electronics", "beauty"])
        self.assertEqual(out["body"]["categoryUrls"], [])
        self.assertEqual(out["body"]["marketplace"], "de")
        self.assertEqual(out["body"]["listType"], "new-releases")
        self.assertEqual(out["body"]["maxItemsPerCategory"], 100)
        self.assertTrue(out["body"]["includeSubcategories"])
        self.assertEqual(out["body"]["maxCategories"], 30)
        self.assertEqual(out["body"]["language"], "en")
        self.assertTrue(out["body"]["debug"])
        self.assertEqual(out["estimated_rows"], 3000)
        self.assertEqual(out["actor_start_events"], 1)
        self.assertEqual(out["memory_mbytes"], 1024)
        self.assertEqual(out["max_total_charge_usd"], 0.5)
        lf = out["local_filters"]
        self.assertEqual(lf["min_rank"], 1)
        self.assertEqual(lf["max_rank"], 50)
        self.assertEqual(lf["min_price"], 10.0)
        self.assertEqual(lf["max_price"], 100.0)
        self.assertEqual(lf["min_rating"], 4.0)
        self.assertEqual(lf["min_reviews"], 100)
        self.assertEqual(lf["max_reviews"], 5000)
        self.assertEqual(lf["min_offers"], 2)
        self.assertEqual(lf["currency"], "usd")
        self.assertEqual(lf["category_name"], "electronics")
        self.assertEqual(lf["asin"], "b0")
        self.assertEqual(lf["contains"], "earbuds")
        self.assertIs(lf["has_price"], True)
        self.assertEqual(lf["sort"], "price-asc")
        self.assertEqual(lf["limit"], 5)

    def test_dry_run_cli_url_normalization(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = q.main(["--category-url", "amazon.co.uk/gp/bestsellers/kids",
                           "--max-items-per-category", "5", "--dry-run"])
        self.assertEqual(code, 0)
        out = json.loads(buf.getvalue())
        self.assertEqual(out["body"]["categoryUrls"],
                         ["https://www.amazon.co.uk/gp/bestsellers/kids"])
        self.assertEqual(out["body"]["categories"], [])
        self.assertEqual(out["estimated_rows"], 5)
        self.assertEqual(out["estimated_cost_usd"], 0.00505)
        self.assertEqual(out["max_total_charge_usd"], 0.00605)
        self.assertEqual(out["targets"][0]["marketplace"], "amazon.co.uk")

    def test_dry_run_note(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            q.main(["--dry-run"])
        note = json.loads(buf.getvalue())["note"]
        for needle in ("$0.001", "$0.00005", "2026-10-20T22:38:46.842Z",
                       "maxTotalChargeUsd", "maxItemsPerCategory", "categoryUrls",
                       "no_results", "512", "256", "1024", "$0.001 buffer"):
            self.assertIn(needle, note, needle)

    def test_cli_missing_token_and_invalid_options(self):
        env = {k: v for k, v in os.environ.items() if k != "APIFY_TOKEN"}
        with mock.patch.dict(os.environ, env, clear=True):
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                code = q.main(["--category", "electronics"])
            self.assertEqual(code, 2)
            self.assertIn("APIFY_TOKEN", err.getvalue())
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            with self.assertRaises(SystemExit):
                q.parse_args(["--token", "abc"])
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = q.main(["--limit", "2", "--max-items-per-category", "0", "--dry-run"])
        self.assertEqual(code, 2)
        self.assertIn("--max-items-per-category", err.getvalue())
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            with self.assertRaises(SystemExit):
                q.parse_args(["--bogus"])

    def test_local_filters(self):
        rows = [
            {"rank": 1, "asin": "B01", "title": "Alpha Earbuds", "price": 19.99,
             "currency": "USD", "rating": 4.5, "reviewCount": 200,
             "numberOfOffers": 3, "category": "Headphones"},
            {"rank": 2, "asin": "B02", "title": "Beta Speaker", "price": 129.0,
             "currency": "USD", "rating": 4.2, "reviewCount": 5000,
             "numberOfOffers": None, "category": "Electronics"},
            {"rank": 3, "asin": "B03", "title": "Gamma Cable", "price": None,
             "currency": "USD", "rating": None, "reviewCount": None,
             "numberOfOffers": None, "category": "Accessories"},
            {"rank": 4, "asin": "B04", "title": "Delta Küche", "price": 50.0,
             "currency": "EUR", "rating": 5.0, "reviewCount": 10,
             "numberOfOffers": 1, "category": "Küche, Haushalt & Wohnen"},
        ]
        self.assertEqual([r["asin"] for r in q.local_filters(rows, min_rank=2, max_rank=3)],
                         ["B02", "B03"])
        self.assertEqual([r["asin"] for r in q.local_filters(rows, min_price=20, max_price=100)],
                         ["B04"])
        self.assertEqual([r["asin"] for r in q.local_filters(rows, min_rating=4.5)],
                         ["B01", "B04"])
        self.assertEqual([r["asin"] for r in q.local_filters(rows, min_reviews=100, max_reviews=1000)],
                         ["B01"])
        self.assertEqual([r["asin"] for r in q.local_filters(rows, min_offers=2)],
                         ["B01"])
        self.assertEqual([r["asin"] for r in q.local_filters(rows, currency="usd")],
                         ["B01", "B02", "B03"])
        self.assertEqual([r["asin"] for r in q.local_filters(rows, category_name="küche")],
                         ["B04"])
        self.assertEqual([r["asin"] for r in q.local_filters(rows, asin="b02")],
                         ["B02"])
        self.assertEqual([r["asin"] for r in q.local_filters(rows, contains="earbuds")],
                         ["B01"])
        self.assertEqual([r["asin"] for r in q.local_filters(rows, has_price=True)],
                         ["B01", "B02", "B04"])

    def test_sorts_and_limit(self):
        rows = [
            {"rank": 3, "asin": "C", "price": 10, "rating": 4.0, "reviewCount": 50},
            {"rank": 1, "asin": "A", "price": None, "rating": None, "reviewCount": None},
            {"rank": 2, "asin": "B", "price": 5, "rating": 4.8, "reviewCount": 500},
        ]
        self.assertEqual([r["asin"] for r in q.local_filters(rows, sort="rank-asc")],
                         ["A", "B", "C"])
        self.assertEqual([r["asin"] for r in q.local_filters(rows, sort="price-asc")],
                         ["B", "C", "A"])
        self.assertEqual([r["asin"] for r in q.local_filters(rows, sort="price-desc")],
                         ["C", "B", "A"])
        self.assertEqual([r["asin"] for r in q.local_filters(rows, sort="rating-desc")],
                         ["B", "C", "A"])
        self.assertEqual([r["asin"] for r in q.local_filters(rows, sort="reviews-desc")],
                         ["B", "C", "A"])
        self.assertEqual([r["asin"] for r in q.local_filters(rows, sort="rank-asc", limit=2)],
                         ["A", "B"])

    def test_run_request_http_shape(self):
        captured = {}

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):  # noqa: A002
                pass

            def do_POST(self):  # noqa: N802
                length = int(self.headers.get("Content-Length") or 0)
                captured["method"] = "POST"
                captured["path"] = self.path
                captured["auth"] = self.headers.get("Authorization")
                captured["ua"] = self.headers.get("User-Agent")
                captured["body"] = json.loads(self.rfile.read(length).decode())
                if captured["path"].startswith("/fail"):
                    self.send_response(500)
                    self.end_headers()
                    self.wfile.write(b'{"error":"boom"}')
                    return
                payload = json.dumps([
                    {"rank": 1, "asin": "B0TEST", "price": 1.5, "currency": "USD"}
                ]).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{server.server_port}"
            payload = {"categoryUrls": [], "categories": ["electronics"]}
            rows = q.run_request(payload, 0.00305, 60, "secret-token", 512, base=base)
            self.assertEqual(rows, [{"rank": 1, "asin": "B0TEST", "price": 1.5, "currency": "USD"}])
            self.assertEqual(captured["method"], "POST")
            self.assertIn(
                "/acts/benthepythondev~amazon-bestsellers-scraper/run-sync-get-dataset-items?",
                captured["path"],
            )
            self.assertIn("maxTotalChargeUsd=0.00305", captured["path"])
            self.assertIn("memory=512", captured["path"])
            self.assertIn("timeout=60", captured["path"])
            self.assertEqual(captured["auth"], "Bearer secret-token")
            self.assertEqual(captured["ua"], "amazon-bestsellers-scraper-skill/1.0")
            self.assertEqual(captured["body"], payload)
            with self.assertRaises(RuntimeError) as ctx:
                q.run_request(payload, 0.00305, 60, "secret-token", 512,
                              base=base + "/fail")
            self.assertIn("HTTP 500", str(ctx.exception))
        finally:
            server.shutdown()
            server.server_close()


class SnapshotTests(unittest.TestCase):
    def test_effective_pricing_selection(self):
        infos = [
            {"pricingModel": "FREE", "startedAt": "2026-01-01T00:00:00.000Z"},
            {"pricingModel": "PAY_PER_EVENT", "startedAt": "2026-10-20T22:38:46.842Z"},
            {"pricingModel": "PAY_PER_EVENT", "startedAt": "2999-01-01T00:00:00.000Z"},
        ]
        chosen = gs.effective_pricing_info(infos)
        self.assertEqual(chosen["startedAt"], "2026-10-20T22:38:46.842Z")
        self.assertIsNone(gs.effective_pricing_info([]))

    def test_event_price_and_tier_prices(self):
        tiered = {"eventTieredPricingUsd": {
            "FREE": {"tieredEventPriceUsd": 0.001},
            "BRONZE": {"tieredEventPriceUsd": 0.0009},
            "GOLD": {"tieredEventPriceUsd": 0.0008},
        }}
        self.assertEqual(gs.event_price(tiered), 0.001)
        self.assertEqual(gs.tier_prices(tiered),
                         {"FREE": 0.001, "BRONZE": 0.0009, "GOLD": 0.0008})
        flat = {"eventPriceUsd": 0.00005}
        self.assertEqual(gs.event_price(flat), 0.00005)
        self.assertEqual(gs.tier_prices(flat), {"FREE": 0.00005})

    def test_parse_input_schema(self):
        schema = {
            "properties": {
                "categories": {"type": "array", "maxItems": 20, "items": {"type": "string"}},
                "maxItemsPerCategory": {"type": "integer", "default": 100, "minimum": 1, "maximum": 100},
                "categoryUrls": {"type": "array", "default": [DEFAULT_HEADPHONES], "prefill": [DEFAULT_HEADPHONES]},
                "marketplace": {"type": "string", "default": "com", "enum": ["com", "de"]},
            }
        }
        keys, max_items, summary = gs.parse_input_schema({"inputSchema": json.dumps(schema)})
        self.assertEqual(keys, ["categories", "categoryUrls", "marketplace", "maxItemsPerCategory"])
        self.assertEqual(max_items, {
            "type": "integer", "default": 100, "prefill": None, "minimum": 1, "maximum": 100,
        })
        self.assertEqual(summary["categories"]["items_type"], "string")
        self.assertEqual(summary["marketplace"]["enum"], ["com", "de"])
        self.assertEqual(summary["categoryUrls"]["default"], [DEFAULT_HEADPHONES])

    def test_committed_snapshot_contract(self):
        snap = json.loads((ROOT / "data" / "actor.json").read_text(encoding="utf-8"))
        self.assertEqual(snap["actor"], "benthepythondev/amazon-bestsellers-scraper")
        self.assertEqual(snap["actor_id"], "ctlIcVonNrSQZPr7M")
        self.assertTrue(snap["is_public"])
        self.assertTrue(snap["is_listed"])
        self.assertFalse(snap["is_deprecated"])
        self.assertEqual(snap["pricing_model"], "PAY_PER_EVENT")
        self.assertEqual(snap["pricing_effective_since"], "2026-10-20T22:38:46.842Z")
        prices = {e["event"]: e["price_usd"] for e in snap["pricing_events"]}
        self.assertEqual(prices, {
            "apify-actor-start": 0.00005,
            "apify-default-dataset-item": 0.001,
        })
        tiers = {e["event"]: e["tier_prices_usd"] for e in snap["pricing_events"]}
        self.assertEqual(tiers["apify-default-dataset-item"]["GOLD"], 0.0008)
        self.assertEqual(tiers["apify-actor-start"]["GOLD"], 0.0000425)
        self.assertEqual(snap["latest_build"]["build_number"], "1.0.8")
        self.assertEqual(snap["latest_build"]["build_id"], "GcdtsbBL51emEq3HT")
        self.assertEqual(snap["latest_build"]["min_memory_mbytes"], 256)
        self.assertEqual(snap["latest_build"]["max_memory_mbytes"], 1024)
        self.assertEqual(snap["input_keys"], [
            "categories", "categoryUrls", "debug", "includeSubcategories",
            "language", "listType", "marketplace", "maxCategories",
            "maxItemsPerCategory",
        ])
        self.assertEqual(snap["input_max_items_per_category"]["maximum"], 100)
        self.assertEqual(snap["input_max_items_per_category"]["default"], 100)
        self.assertEqual(snap["default_run_options"],
                         {"build": "latest", "memory_mbytes": 512, "timeout_secs": 3600})
        self.assertEqual(snap["actor_permission_level"], "LIMITED_PERMISSIONS")
        self.assertEqual(snap["run_permissions"], ["datasets.write"])
        self.assertTrue(snap["standby"]["is_enabled"])
        self.assertEqual(snap["standby"]["url"], STANDBY_URL)
        self.assertEqual(snap["standby"]["max_requests_per_run"], 4)
        self.assertEqual(snap["input_schema"]["categoryUrls"]["default"], [DEFAULT_HEADPHONES])


class ExamplesTests(unittest.TestCase):
    def test_examples_are_valid_json(self):
        files = sorted(EXAMPLES.glob("*.json"))
        self.assertGreaterEqual(len(files), 12)
        for path in files:
            json.loads(path.read_text(encoding="utf-8"))

    def test_example_inputs_match_schema_keys(self):
        snap = json.loads((ROOT / "data" / "actor.json").read_text(encoding="utf-8"))
        keys = set(snap["input_keys"])
        valid_markets = set(snap["input_schema"]["marketplace"]["enum"])
        valid_lists = set(snap["input_schema"]["listType"]["enum"])
        for path in sorted(EXAMPLES.glob("input-*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertTrue(set(data).issubset(keys), path.name)
            if "marketplace" in data:
                self.assertIn(data["marketplace"], valid_markets, path.name)
            if "listType" in data:
                self.assertIn(data["listType"], valid_lists, path.name)
        invalid = json.loads((EXAMPLES / "input-invalid-slug.json").read_text(encoding="utf-8"))
        self.assertEqual(invalid, {"categoryUrls": [], "categories": ["not a slug!"]})

    def test_headphones_sample_row(self):
        rows = json.loads((EXAMPLES / "real-sample-output.json").read_text(encoding="utf-8"))
        self.assertEqual(len(rows), 3)
        for row in rows:
            self.assertEqual(sorted(row.keys()), sorted(REQUIRED_FIELDS))
            self.assertEqual(row["position"], row["rank"])
            self.assertEqual(row["name"], row["title"])
            self.assertEqual(row["thumbnail"], row["image"])
            self.assertEqual(row["marketplace"], "amazon.com")
            self.assertEqual(row["listType"], "bestsellers")
            self.assertEqual(row["currency"], "USD")
            self.assertTrue(row["url"].startswith("https://www.amazon.com/dp/"))
        top = rows[0]
        self.assertEqual(top["rank"], 1)
        self.assertEqual(top["asin"], "B0HJB69GJL")
        self.assertEqual(top["price"], 129)
        self.assertEqual(top["priceText"], "$129.00")
        self.assertEqual(top["category"], "Headphones")
        self.assertEqual(top["categoryId"], "172541")
        self.assertEqual(top["parentCategoryUrl"], None)
        self.assertIn("scrapedAt", top)

    def test_other_samples(self):
        slug = json.loads((EXAMPLES / "slug-sample-output.json").read_text(encoding="utf-8"))
        self.assertEqual(len(slug), 2)
        self.assertEqual([r["asin"] for r in slug], ["B08JHCVHTY", "B0DCH8VDXF"])
        self.assertTrue(all(r["categoryId"] == "electronics" for r in slug))
        new = json.loads((EXAMPLES / "new-releases-sample-output.json").read_text(encoding="utf-8"))
        self.assertEqual(len(new), 2)
        self.assertTrue(all(r["listType"] == "new-releases" for r in new))
        sub = json.loads((EXAMPLES / "subcategories-sample-output.json").read_text(encoding="utf-8"))
        self.assertEqual(len(sub), 8)
        self.assertEqual({r["categoryId"] for r in sub}, {"electronics", "502394", "1077068", "281407"})
        for row in sub:
            if row["categoryId"] == "electronics":
                self.assertIsNone(row["parentCategoryUrl"])
            else:
                self.assertEqual(row["parentCategoryUrl"],
                                 "https://www.amazon.com/gp/bestsellers/electronics")
        de = json.loads((EXAMPLES / "de-sample-output.json").read_text(encoding="utf-8"))
        self.assertEqual(len(de), 2)
        self.assertTrue(all(r["currency"] == "EUR" and r["marketplace"] == "amazon.de" for r in de))
        self.assertTrue(all(r["price"] is None for r in de))
        self.assertEqual(de[0]["category"], "Küche, Haushalt & Wohnen")
        self.assertEqual(de[1]["rating"], None)
        invalid = json.loads((EXAMPLES / "invalid-sample-output.json").read_text(encoding="utf-8"))
        self.assertEqual(invalid, [{
            "status": "no_results",
            "message": "The run finished and found no results for this input.",
        }])


class DocsTests(unittest.TestCase):
    def test_readme_and_llms(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        for needle in (
            "npx skills add benthepythondev00/amazon-bestsellers-scraper-skill --skill amazon-bestsellers-scraper -y",
            ACTOR_URL, MCP_URL, STANDBY_URL, "21 flat keys", "9 optional keys",
            "from $0.80 / 1,000 products", "0.001", "0.00005", "1.0.8",
        ):
            self.assertIn(needle, readme, needle)
        for needle in (
            "npx skills add benthepythondev00/amazon-bestsellers-scraper-skill --skill amazon-bestsellers-scraper -y",
            ACTOR_URL, MCP_URL,
            "https://raw.githubusercontent.com/benthepythondev00/amazon-bestsellers-scraper-skill/main/skills/amazon-bestsellers-scraper/SKILL.md",
            "references/actor-inputs.md", "references/output-fields.md",
            "schema.jsonld", "21 flat fields", "0.001", "0.00005", "1.0.8",
        ):
            self.assertIn(needle, llms, needle)

    def test_schema_jsonld(self):
        data = json.loads((ROOT / "schema.jsonld").read_text(encoding="utf-8"))
        self.assertEqual(data["@context"], "https://schema.org")
        self.assertEqual(data["@type"], "SoftwareSourceCode")
        self.assertEqual(data["codeRepository"],
                         "https://github.com/benthepythondev00/amazon-bestsellers-scraper-skill")
        self.assertEqual(data["license"], "https://opensource.org/licenses/MIT")
        self.assertEqual(data["datePublished"], "2026-12-30")
        self.assertEqual(data["dateModified"], "2026-12-30")
        self.assertEqual(data["author"]["name"], "Ben")
        self.assertEqual(data["isBasedOn"]["@type"], "SoftwareApplication")
        self.assertEqual(data["isBasedOn"]["url"], ACTOR_URL)
        text = json.dumps(data)
        for bad in ("HowTo", "FAQPage", "SpecialAnnouncement", "ClaimReview"):
            self.assertNotIn(bad, text)

    def test_bundle_public_scan(self):
        banned = ("benthepythondev.github.io", "checkout.stripe.com", "buy.stripe.com",
                  "gumroad", "rapidapi", "paypal", "api.market", "whop.com",
                  "lemonsqueezy", "paddle.com", "mcpize", "zyla", "apilayer",
                  "listingrail", "apihub")
        for path in ROOT.rglob("*"):
            if (not path.is_file() or ".git" in path.parts or "tests" in path.parts
                    or "__pycache__" in path.parts or path.suffix == ".pyc"
                    or path.name == ".gitignore"):
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            lower = text.lower()
            for bad in banned:
                self.assertNotIn(bad, lower, f"{bad} in {path.relative_to(ROOT)}")
            if path.suffix in (".md", ".txt", ".json", ".jsonld"):
                for dash in ("\u2014", "\u2013"):
                    self.assertNotIn(dash, text, f"dash in {path.relative_to(ROOT)}")
                for invisible in ("\u200b", "\u200c", "\u200d", "\ufeff"):
                    self.assertNotIn(invisible, text, f"invisible in {path.relative_to(ROOT)}")
            if path.suffix in (".md", ".txt"):
                for marker in ("TODO", "TBD", "lorem", "placeholder text",
                               "Let me keep", "No: defaults"):
                    self.assertNotIn(marker, text, f"{marker} in {path.relative_to(ROOT)}")


if __name__ == "__main__":
    unittest.main()
