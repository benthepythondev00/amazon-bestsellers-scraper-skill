# Amazon Bestsellers Scraper: Agent Skill (SKILL.md + CLI) for Coding Agents

Amazon Bestsellers Scraper is an Apify Actor that returns the full top 100 of any Amazon Best Sellers or New Releases category as flat JSON rows. Give it category links or slugs on amazon.com, amazon.co.uk, amazon.de, amazon.fr, amazon.it, amazon.es, amazon.ca or amazon.co.jp, and it returns rank, ASIN, title, clean product link, image, price, currency, offers count, rating, review count, category name, category node, list type and marketplace. This repository packages the Actor as a portable agent skill (`skills/amazon-bestsellers-scraper/SKILL.md`) plus a standard-library Python CLI so Claude Code, Cursor, Codex, Gemini CLI and other agents that load Agent Skills can pull Amazon bestseller and new-release data, walk subcategories, filter locally and keep every run under a cost cap.

Last verified: 2026-12-30 against Actor `benthepythondev/amazon-bestsellers-scraper` (id `ctlIcVonNrSQZPr7M`), build `1.0.8` (`GcdtsbBL51emEq3HT`).

## Install

```bash
npx skills add benthepythondev00/amazon-bestsellers-scraper-skill --skill amazon-bestsellers-scraper -y
```

Live runs need an Apify API token in `APIFY_TOKEN`. A dry run needs no token and spends nothing. No Amazon account, login, cookie or Amazon API key is required.

## Quick start

```bash
export APIFY_TOKEN=...
python3 skills/amazon-bestsellers-scraper/scripts/query_amazon_bestsellers.py \
  --category electronics --max-items-per-category 2 --output rows.json
```

Preview the exact request, resolved targets and charge cap without spending:

```bash
python3 skills/amazon-bestsellers-scraper/scripts/query_amazon_bestsellers.py --dry-run
```

Fetch the top 3 Headphones & Earbuds ranks by link, fetch New Releases, or walk subcategories:

```bash
python3 skills/amazon-bestsellers-scraper/scripts/query_amazon_bestsellers.py \
  --category-url "https://www.amazon.com/Best-Sellers-Electronics-Headphones-Earbuds/zgbs/electronics/172541" \
  --max-items-per-category 3

python3 skills/amazon-bestsellers-scraper/scripts/query_amazon_bestsellers.py \
  --category electronics --list-type new-releases --max-items-per-category 2

python3 skills/amazon-bestsellers-scraper/scripts/query_amazon_bestsellers.py \
  --category electronics --include-subcategories --max-categories 4 \
  --max-items-per-category 2 --min-price 10 --sort price-asc --limit 5
```

The CLI sends all 9 Actor inputs explicitly, defaults to the Headphones & Earbuds link with `--max-items-per-category 3 --memory-mbytes 512`, and caps each run with `maxTotalChargeUsd`. Local filters run after the paid fetch and never reduce billed rows.

## What does the Actor return?

A product row has 21 flat keys: `rank`, `asin`, `title`, `url`, `image`, `price`, `priceText`, `currency`, `numberOfOffers`, `rating`, `reviewCount`, `category`, `categoryId`, `categoryUrl`, `parentCategoryUrl`, `listType`, `marketplace`, `position`, `name`, `thumbnail` and `scrapedAt`. `position`, `name` and `thumbnail` repeat `rank`, `title` and `image` for compatibility with `junglee/amazon-bestsellers`; `currency` is an ISO code and the symbol is in `priceText`. Nulls stay in the row. The full field table, null rules and live rows are in [skills/amazon-bestsellers-scraper/references/output-fields.md](skills/amazon-bestsellers-scraper/references/output-fields.md).

The input schema has 9 optional keys: `categoryUrls` (array, max 20, schema default Headphones & Earbuds on amazon.com), `categories` (slugs, max 20), `marketplace` (`com`, `co.uk`, `de`, `fr`, `it`, `es`, `ca`, `co.jp`), `listType` (`bestsellers` or `new-releases`), `maxItemsPerCategory` (1 to 100, default 100), `includeSubcategories`, `maxCategories` (1 to 5000, default 20), `language` (`local` or `en`) and `debug`. The Actor runs with `LIMITED_PERMISSIONS` and `datasets.write` only. Standby HTTP mode is enabled at `https://benthepythondev--amazon-bestsellers-scraper.apify.actor` and returns at most 20 rows per request.

## Pricing and cost caps

Checked live on the Apify Store API on 2026-12-30 (`PAY_PER_EVENT`, effective since `2026-10-20T22:38:46.842Z`):

| Apify plan | Per product (`apify-default-dataset-item`) | Actor Start per GB, min 1 event (`apify-actor-start`) | 2 rows at 512 MB | 3 rows at 512 MB | 100 rows at 512 MB |
| --- | ---: | ---: | ---: | ---: | ---: |
| Free | `$0.001` | `$0.00005` | `$0.00205` | `$0.00305` | `$0.10005` |
| Bronze | `$0.0009` | `$0.0000475` | `$0.0018475` | `$0.0027475` | `$0.0900475` |
| Silver | `$0.00085` | `$0.000045` | `$0.001745` | `$0.002595` | `$0.085045` |
| Gold | `$0.0008` | `$0.0000425` | `$0.0016425` | `$0.0024425` | `$0.0800425` |
| Platinum | `$0.0008` | `$0.0000425` | `$0.0016425` | `$0.0024425` | `$0.0800425` |
| Diamond | `$0.0008` | `$0.0000425` | `$0.0016425` | `$0.0024425` | `$0.0800425` |

The public Store API record lists FREE through GOLD, and the authenticated owner record also lists PLATINUM and DIAMOND at the Gold rate. The Store markdown twin shows `from $0.80 / 1,000 products`. Memory is allowed from 256 to 1024 MB, so the start event is always one event; the CLI sends 512 MB and the live default is 512 MB. `maxItemsPerCategory` applies per category, so the Free ceiling is `categories * maxItemsPerCategory * $0.001 + start_events * $0.00005`. With `includeSubcategories` the ceiling is `maxCategories * maxItemsPerCategory` rows, and the CLI estimates that upper bound. The CLI adds a `$0.001` buffer, so `--max-items-per-category 3` sends `maxTotalChargeUsd=0.00405` and 2 rows send `0.00305`. A run that reads nothing still saves and bills one `no_results` row plus the start event (`$0.00105` on Free). State the estimate before the first paid run and keep the cap.

## What does a live run return?

Live runs on 2026-12-30 on build `1.0.8`, 512 MB:

- Run `nZtbOjyMPCVGqcZQB` (dataset `p6QahnE9HIKVB7vpo`, cap `$0.00405`): 3 Headphones & Earbuds rows in 4.5 seconds and 1 request: rank 1 `B0HJB69GJL` Apple AirPods 5 `$129.00` (4.5 stars, 1,467 ratings), rank 2 `B0FQFB8FMG` AirPods Pro 3 `$199.99` (4.5, 20,814), rank 3 `B0D7FVQ1ZB` Apple EarPods (Lightning) `$15.00` (4.6, 20,860). Charged 1 start and 3 product events.
- Run `cGjCbxdwaPiZuoULJ` (dataset `vWsPDTpSP1gNmSaIj`, `categoryUrls: []`, `categories: ["electronics"]`, 2 items): 2 rows (`B08JHCVHTY` `$11.99`, `B0DCH8VDXF` `$19.00`), finished in 1 request.
- Run `rjZgHvgOFNBb5Llxk` (dataset `wn1ba3XSlpco7bbvJ`, `listType: "new-releases"`, `categoryUrls: []`, 2 items): 2 rows (`B0HCVX8XHV` `$19.79`, `B0HJB69GJL` `$129.00`), finished in 1 request.
- Run `KnMbECjvmb7i0mv1v` (dataset `jNqGeJab5skdwfMbE`, `includeSubcategories: true`, `maxCategories: 4`, 2 items): 8 rows from Electronics, Camera & Photo (`502394`), Car Electronics (`1077068`) and Accessories & Supplies (`281407`), each child with `parentCategoryUrl`, in 4 requests.
- Run `lXgFtE1kQqq9les6m` (dataset `8f1dja0U2agfMbKdz`, `marketplace: "de"`, `categories: ["kitchen"]`, 2 items): 2 rows, `category: "Küche, Haushalt & Wohnen"`, `currency: "EUR"`, both `price: null`; the second row also had `rating: null` and `reviewCount: null`.
- Run `HhKL8y7prZWzcInvd` (dataset `lwvfKBcRr46dymBks`, `categories: ["not a slug!"]`): `SUCCEEDED` with one `no_results` sentinel row, no `SUMMARY`, charged 1 start and 1 product event.
- Run `gFKuX57WSUWChpdeD` (dataset `DB9BvQnUy7VgSpoI6`, bundled CLI `--category electronics --max-items-per-category 2 --min-price 10 --sort price-asc`, cap `$0.00305`): 2 rows sorted by price in 3.4 seconds.
- Standby POST on 2026-12-30 with `{"categories":["electronics"],"categoryUrls":[],"maxItemsPerCategory":2}` answered HTTP 200 in 5.42 seconds with 2 rows; a request with no token answered HTTP 401 `api-token-missing`.

The 12 batch verification runs together billed 29 product events (2 of them `no_results` rows) and 12 start events, about `$0.0296` on Free rates and `$0.0267` at the account's Bronze rates.

## Verified limits and traps

- **The schema default on `categoryUrls` adds Headphones to slug runs.** Omitting `categoryUrls` while passing `categories` makes Apify inject the Headphones & Earbuds link, so the run reads both categories. Run `TcyoeBBupHChlCaB2` returned 3 rows from 2 categories for `categories: ["electronics"]`. Send `"categoryUrls": []` with slugs; the CLI does.
- **Empty and invalid inputs differ.** `{}` gets the default Headphones link and 100 items (run `k5Pu88CI09YqwCydr`, capped at 1 row). Explicit empty arrays fall back to sample category `electronics/172541` with a note in `SUMMARY` (run `wzsi4cC17Uv2Z0V13`). An invalid slug or non-Best-Sellers link returns one `no_results` row, skips `SUMMARY`, and bills 1 start and 1 product event (runs `HhKL8y7prZWzcInvd`, `FRUOLzbejZXSKk5IR`).
- **`maxItemsPerCategory` is per category and capped at 100.** `maxCategories` counts start categories. `includeSubcategories` walks child categories level by level until `maxCategories`; each category can save up to `maxItemsPerCategory` rows.
- **Non-US marketplaces localize category names and can return null prices.** Narrow fields such as `price`, `rating` and `reviewCount` are nullable; `currency` still carries the marketplace code.
- **Ranks and prices move quickly.** Keep `scrapedAt`, `categoryUrl` and `asin` with saved extracts. Short categories happen when Amazon's own list has gaps, and the run status message names the count.
- **Anti-bot handling is automatic.** About one request in eight gets a captcha page; the Actor retries with a new session up to 6 times and moves from direct to datacenter and then residential proxy. No Amazon login or proxy setup is needed from the user.
- **Stops and continuation.** `SUMMARY.stop_reason` is `finished`, `charge_limit`, `time_limit` or `aborted`. Progress is stored under `PROGRESS`, and a resurrected run skips ASINs already saved in a category.
- **Rights and terms.** Amazon's `robots.txt` answered HTTP 200 (7,947 bytes) on 2026-12-30 and does not disallow `/gp/bestsellers` or `/gp/new-releases`; it disallows account and cart paths. Product data is public; check Amazon's Conditions of Use and your local law before republishing.

## What is inside

| File | Contents |
| --- | --- |
| [skills/amazon-bestsellers-scraper/SKILL.md](skills/amazon-bestsellers-scraper/SKILL.md) | Skill instructions with YAML frontmatter (`name`, `description`, `license: MIT`), scope, output field groups, setup, live pricing, 12 verified limits and traps, CLI quick start, input table, live run evidence, workflow, references and attribution. |
| [skills/amazon-bestsellers-scraper/scripts/query_amazon_bestsellers.py](skills/amazon-bestsellers-scraper/scripts/query_amazon_bestsellers.py) | Standard-library CLI: normalizes category links, validates slugs, marketplace, list type, bounds and memory (256 to 1024 MB), estimates rows and start events, computes the Free cost cap with a `$0.001` buffer, sends all 9 inputs explicitly, calls `run-sync-get-dataset-items`, filters, sorts and writes JSON. Reads `APIFY_TOKEN` from the environment only. |
| [skills/amazon-bestsellers-scraper/references/actor-inputs.md](skills/amazon-bestsellers-scraper/references/actor-inputs.md) | All 9 inputs, schema defaults and the added-default trap, legacy aliases, target parsing, fetch and retry rules, live pricing tiers, cost math, Standby HTTP API and the 12 dated live runs. |
| [skills/amazon-bestsellers-scraper/references/output-fields.md](skills/amazon-bestsellers-scraper/references/output-fields.md) | All 21 fields, types, null rules, live sample rows, the `no_results` sentinel row, `SUMMARY` keys and Standby response shape. |
| [skills/amazon-bestsellers-scraper/references/amazon-notes.md](skills/amazon-bestsellers-scraper/references/amazon-notes.md) | Amazon page data flow, anti-bot routes, supported marketplaces and slugs, unsupported lists, live page and robots probes, terms notes, related Actors and official links. |
| [skills/amazon-bestsellers-scraper/examples/](skills/amazon-bestsellers-scraper/examples) | Runnable inputs and live outputs from the 2026-12-30 runs: Headphones top 3 (3 rows), electronics slug (2 rows), new releases (2 rows), subcategory walk (8 rows), amazon.de kitchen (2 rows) and invalid slug (`no_results` row). |
| [scripts/generate_snapshot.py](scripts/generate_snapshot.py) | Refreshes `data/actor.json` from the public Apify Store API and latest build definition, and fails on drift with `--check`. |
| [tests/test_skill.py](tests/test_skill.py) | Offline tests for frontmatter, prose hygiene, documented traps, field coverage, URL and slug normalization, payload validation, cost caps, CLI dry runs, local filters, HTTP request shape, snapshot contract, sample rows, JSON-LD, install docs and prohibited links. |
| [schema.jsonld](schema.jsonld) | Schema.org `SoftwareSourceCode` metadata for this skill repository. |
| [llms.txt](llms.txt) | Agent discovery summary linking the skill, references, examples and live Actor. |

## Verify locally

```bash
python3 -m unittest discover -s tests -v
python3 scripts/generate_snapshot.py --check
```

The test suite is offline. `generate_snapshot.py --check` calls the public Apify Store API and the build endpoint, and confirms the committed metadata, effective pricing, input bounds, memory limits, Standby settings and build version still match the live Actor.

## Attribution and live product

Built and maintained by Ben ([benthepythondev on Apify](https://apify.com/benthepythondev)). Run the Actor, inspect pricing or connect it through MCP:

- Actor page: https://apify.com/benthepythondev/amazon-bestsellers-scraper
- Markdown twin: https://apify.com/benthepythondev/amazon-bestsellers-scraper.md
- MCP endpoint: https://mcp.apify.com/?tools=benthepythondev/amazon-bestsellers-scraper
- Apify Console API tokens: https://console.apify.com/account/integrations
- Standby endpoint: https://benthepythondev--amazon-bestsellers-scraper.apify.actor

Related Actors checked live on 2026-12-30: [Amazon Product Scraper](https://apify.com/benthepythondev/amazon-product-scraper), [Amazon Search Scraper](https://apify.com/benthepythondev/amazon-search-scraper), [eBay Scraper](https://apify.com/benthepythondev/ebay-scraper), [Walmart Scraper](https://apify.com/benthepythondev/walmart-scraper), [BestBuy Scraper](https://apify.com/benthepythondev/bestbuy-scraper), [Ecommerce Price Monitor](https://apify.com/benthepythondev/ecommerce-price-monitor).

## License

MIT for the skill package, documentation and scripts. Listing data comes from public Amazon Best Sellers and New Releases pages and belongs to Amazon and the listed sellers. Review Amazon's Conditions of Use and local law before republishing rows, and keep `url`, `asin`, `categoryUrl` and `scrapedAt` with stored extracts.
