---
name: amazon-bestsellers-scraper
description: Fetch the full top 100 ranked products of any Amazon Best Sellers or New Releases category as flat JSON rows through the Amazon Bestsellers Scraper Apify Actor (rank, ASIN, title, clean /dp/ link, price, priceText, ISO currency, rating, reviewCount, numberOfOffers, image, category name and node id, parentCategoryUrl, listType and marketplace). Use for Amazon product research, category mapping, competitor and price tracking, ASIN exports and new-release monitoring across amazon.com, .co.uk, .de, .fr, .it, .es, .ca and .co.jp with optional subcategory walks. Needs an Apify API token, no Amazon login or browser. Includes a standard-library Python CLI with maxTotalChargeUsd cost caps, --dry-run and local filters.
license: MIT
---

# Amazon Bestsellers Scraper

## What does this skill return?

The [Amazon Bestsellers Scraper Apify Actor](https://apify.com/benthepythondev/amazon-bestsellers-scraper) (Actor id `ctlIcVonNrSQZPr7M`, latest build `1.0.8`) returns the full top 100 of any Amazon Best Sellers or New Releases category as flat JSON rows. Each row has 21 keys: `rank`, `asin`, `title`, clean `/dp/<ASIN>` `url`, `image`, numeric `price`, `priceText`, ISO `currency`, `numberOfOffers`, `rating`, `reviewCount`, `category`, `categoryId`, `categoryUrl`, `parentCategoryUrl`, `listType`, `marketplace`, the aliases `position`, `name`, `thumbnail`, and `scrapedAt`. Give category links or slugs on amazon.com, amazon.co.uk, amazon.de, amazon.fr, amazon.it, amazon.es, amazon.ca or amazon.co.jp, or walk subcategories with `includeSubcategories` and `maxCategories`. You need an Apify API token; no Amazon login, account, cookie or browser is used.

Use this skill for Amazon category snapshots, product research, new-release monitoring, price and rank tracking, ASIN exports, and subcategory walks. Do not use it for Amazon keyword search (use the related [Amazon Product Scraper](https://apify.com/benthepythondev/amazon-product-scraper)), product detail pages, seller offers or reviews; the list page carries only the fields above.

## Output fields

Full meaning, null rules and a live row are in [references/output-fields.md](references/output-fields.md).

| Group | Fields |
| --- | --- |
| Identity | `rank`, `asin`, `title`, `url` |
| Aliases | `position`, `name`, `thumbnail` (repeat `rank`, `title`, `image`) |
| Pricing | `price`, `priceText`, `currency`, `numberOfOffers` |
| Reviews | `rating`, `reviewCount` |
| Category | `category`, `categoryId`, `categoryUrl`, `parentCategoryUrl`, `listType`, `marketplace` |
| Media and time | `image`, `scrapedAt` |

Nulls stay in the row. `price` is a number or null; `currency` is always an ISO code such as `USD` or `EUR`. `categoryId` is the numeric node when the link has one (`172541`, `502394`) and the slug otherwise (`electronics`, `kitchen`).

## Setup

1. Get an Apify API token from [Apify Console](https://console.apify.com/account/integrations) and export it as `APIFY_TOKEN`, or sign in with the Apify CLI (`apify login`). The bundled CLI reads the token from the environment only and has no `--token` flag.
2. Install this skill:

```bash
npx skills add benthepythondev00/amazon-bestsellers-scraper-skill --skill amazon-bestsellers-scraper -y
```

3. Or connect through the Apify MCP endpoint:

`https://mcp.apify.com/?tools=benthepythondev/amazon-bestsellers-scraper`

## How much does a run cost?

Live Store pricing checked on 2026-12-30: pay per event (`PAY_PER_EVENT`), effective since `2026-10-20T22:38:46.842Z`, build `1.0.8`:

| Apify plan | Per saved product (`apify-default-dataset-item`) | Actor Start per GB, min 1 event (`apify-actor-start`) | 2 rows at 512 MB | 3 rows at 512 MB | 100 rows at 512 MB |
| --- | ---: | ---: | ---: | ---: | ---: |
| Free | `$0.001` | `$0.00005` | `$0.00205` | `$0.00305` | `$0.10005` |
| Bronze | `$0.0009` | `$0.0000475` | `$0.0018475` | `$0.0027475` | `$0.0900475` |
| Silver | `$0.00085` | `$0.000045` | `$0.001745` | `$0.002595` | `$0.085045` |
| Gold and above | `$0.0008` | `$0.0000425` | `$0.0016425` | `$0.0024425` | `$0.0800425` |

The live Store markdown twin shows `from $0.80 / 1,000 products` (the Gold rate). The public Store API record lists FREE through GOLD; the authenticated owner record also lists PLATINUM and DIAMOND at the Gold rate. Memory is allowed from 256 to 1024 MB, so the start event is always one event. The live default run memory is 512 MB and the default timeout is 3600 seconds. `maxItemsPerCategory` applies per category, so the Free ceiling is `categories * maxItemsPerCategory * $0.001 + start_events * $0.00005`; with `includeSubcategories` the ceiling is `maxCategories * maxItemsPerCategory` rows. The bundled CLI adds a `$0.001` buffer, so 2 rows send `maxTotalChargeUsd=0.00305` and 3 rows send `0.00405`. A run that reads nothing still saves and bills one `no_results` row plus the start event (`$0.00105` on Free). State the estimate before the first paid run and keep `maxTotalChargeUsd`.

## Verified limits and traps

Checked against live build `1.0.8` (`GcdtsbBL51emEq3HT`), the Store API, the build schema, the Actor source and 12 live runs on 2026-12-30:

1. **The schema default on `categoryUrls` adds Headphones to slug runs.** `categoryUrls` defaults to the Headphones & Earbuds link on amazon.com. Run `TcyoeBBupHChlCaB2` sent `{"categories":["electronics"],"maxItemsPerCategory":2}` and Apify injected the default link, so the run read both categories and returned 3 rows before `charge_limit`. Run `xy1YC0aQ1AuPMT1fv` with `listType: "new-releases"` returned 2 default bestsellers rows plus 1 new-releases row. Pass `"categoryUrls": []` with `categories`; the bundled CLI sends both arrays explicitly.
2. **Empty and invalid inputs have three different results.** `{}` (`k5Pu88CI09YqwCydr`) gets the schema default Headphones link and `maxItemsPerCategory: 100`; with a `$0.00106` cap it saved 1 row and stopped with `charge_limit`. Explicit empty arrays `{"categoryUrls":[],"categories":[]}` (`wzsi4cC17Uv2Z0V13`) hit the source fallback sample category `electronics/172541` and record a note in `SUMMARY`. An invalid slug (`HhKL8y7prZWzcInvd`) or a non-Best-Sellers link (`FRUOLzbejZXSKk5IR`) ends `SUCCEEDED` with one row `{"status":"no_results","message":"The run finished and found no results for this input."}`, no `SUMMARY` record, and bills 1 start event plus 1 product event.
3. **`maxItemsPerCategory` is 1 to 100 and per category.** Two slugs at 100 can save up to 200 rows (about `$0.20005` on Free). `maxCategories` is 1 to 5000 and counts start categories. `categoryUrls` and `categories` each hold at most 20 items. The CLI rejects out-of-range values and invalid slugs before spending.
4. **Subcategory walks set `parentCategoryUrl` and stop at `maxCategories`.** Run `KnMbECjvmb7i0mv1v` with `includeSubcategories: true`, `maxCategories: 4`, `maxItemsPerCategory: 2` returned 8 rows from Electronics (`electronics`), Camera & Photo (`502394`), Car Electronics (`1077068`) and Accessories & Supplies (`281407`), each child with `parentCategoryUrl: "https://www.amazon.com/gp/bestsellers/electronics"`. The status message notes that more subcategories exist. Each category costs up to `maxItemsPerCategory` rows, so estimate `maxCategories * maxItemsPerCategory`.
5. **Non-US marketplaces localize category names and can return null prices.** Run `lXgFtE1kQqq9les6m` on `amazon.de` with slug `kitchen` returned `category: "Küche, Haushalt & Wohnen"`, `currency: "EUR"`, and `price: null`, `priceText: null` on both rows; the second row also had `rating: null` and `reviewCount: null`. Treat price, rating and review count as nullable.
6. **`language: "local"` keeps titles in one language.** `local` is the default and sends the marketplace `Accept-Language`. `en` asks for Amazon's English view, which translates only part of the titles and can mix languages. Each marketplace has its own slugs; copy a category link into `categoryUrls` when a slug is uncertain.
7. **Ranks and prices move between runs.** Two Electronics runs minutes apart on 2026-12-30 returned different review counts for rank 1. Keep `scrapedAt`, `categoryUrl` and `asin` with saved extracts, and compare snapshots by those keys.
8. **Short categories happen.** Amazon lists at most 100 products per category and some lists have gaps (Camera & Photo listed ranks 1 to 46 and 51 to 100 on the author's 2026-10-21 test). The run status message names each short category and its count.
9. **Anti-bot routes are automatic.** About one quick request in eight gets Amazon's captcha page. The Actor drops the session and retries up to 6 times, then moves from direct requests to Apify datacenter proxy and then residential proxy in the marketplace country. It never solves a captcha, never needs an Amazon account, and fails only when every category was refused and nothing was saved.
10. **Stops and continuation.** `SUMMARY.stop_reason` is `finished`, `charge_limit`, `time_limit` or `aborted`. A `charge_limit` or `time_limit` stop saves rows already read and leaves unfinished categories queued; `categories_not_read` counts them. Progress lives under key `PROGRESS` and a resurrected run skips ASINs already saved in a category.
11. **Standby HTTP mode is enabled.** Live `standbyUrl` is `https://benthepythondev--amazon-bestsellers-scraper.apify.actor`, Bearer `APIFY_TOKEN` required, at most 20 rows per request. HTTP 400, 404, 502 and 504 are not billed; HTTP 200 is the charged answer; the handler calls Actor.charge for the product event on each returned row, while the live Standby run recorded 1 start event and 0 dataset-item events in chargedEventCounts. A 2026-12-30 POST `{"categories":["electronics"],"categoryUrls":[],"maxItemsPerCategory":2}` answered HTTP 200 in 5.42 seconds with 2 rows (`B08JHCVHTY` `$11.99`, `B0DCH8VDXF` `$19.00`); a request with no token answered HTTP 401 `api-token-missing`. Rows are returned in the HTTP response, not saved to the default dataset, and the Standby run keeps 1024 MB warm until `idleTimeoutSecs` 300.
12. **Rights and terms.** The Actor and skill read public Amazon pages without an account and return product data, not personal data; they are independent of Amazon. Amazon's `robots.txt` answered HTTP 200 (7,947 bytes) on 2026-12-30 and does not disallow `/gp/bestsellers` or `/gp/new-releases`; it disallows account and cart paths such as `/gp/cart` and `/gp/sign-in`. Check Amazon's Conditions of Use and your local law before republishing rows.

## Quick start with the bundled script

The script uses only the Python standard library. Preview the payload and cap without spending:

```bash
python3 skills/amazon-bestsellers-scraper/scripts/query_amazon_bestsellers.py --dry-run
```

Fetch the top 3 Headphones & Earbuds ranks on amazon.com:

```bash
export APIFY_TOKEN=...
python3 skills/amazon-bestsellers-scraper/scripts/query_amazon_bestsellers.py \
  --category-url "https://www.amazon.com/Best-Sellers-Electronics-Headphones-Earbuds/zgbs/electronics/172541" \
  --max-items-per-category 3 --output rows.json
```

Fetch 2 rows from a slug and filter locally:

```bash
python3 skills/amazon-bestsellers-scraper/scripts/query_amazon_bestsellers.py \
  --category electronics --max-items-per-category 2 \
  --min-price 10 --sort price-asc --limit 1
```

New Releases and a subcategory walk:

```bash
python3 skills/amazon-bestsellers-scraper/scripts/query_amazon_bestsellers.py \
  --category electronics --list-type new-releases --max-items-per-category 2

python3 skills/amazon-bestsellers-scraper/scripts/query_amazon_bestsellers.py \
  --category electronics --include-subcategories --max-categories 4 \
  --max-items-per-category 2
```

A German marketplace query:

```bash
python3 skills/amazon-bestsellers-scraper/scripts/query_amazon_bestsellers.py \
  --category kitchen --marketplace de --max-items-per-category 2
```

Useful flags: `--category-url`, `--category`, `--marketplace`, `--list-type`, `--max-items-per-category` (1 to 100, default 3), `--include-subcategories`, `--max-categories` (default 20), `--language`, `--debug`, `--memory-mbytes` (256 to 1024, default 512), `--max-charge-usd`, `--timeout`, local filters `--min-rank`, `--max-rank`, `--min-price`, `--max-price`, `--min-rating`, `--min-reviews`, `--max-reviews`, `--min-offers`, `--currency`, `--category-name`, `--asin`, `--contains`, `--has-price`, sorting `--sort rank-asc|price-asc|price-desc|rating-desc|reviews-desc`, `--limit`, `--output` and `--dry-run`. Local filters inspect only rows the paid call returned and do not lower the charge.

## Actor inputs

| Key | Type | Default | Limits | Meaning |
| --- | --- | --- | --- | --- |
| `categoryUrls` | array of strings | default and prefill `["https://www.amazon.com/Best-Sellers-Electronics-Headphones-Earbuds/zgbs/electronics/172541"]` | up to 20 | Best Sellers or New Releases links. The link decides marketplace and list. |
| `categories` | array of strings | none | up to 20 | Category slugs such as `electronics` or `electronics/172541`, read with `marketplace` and `listType`. |
| `marketplace` | string | `com` | `com`, `co.uk`, `de`, `fr`, `it`, `es`, `ca`, `co.jp` | Marketplace for slugs only. |
| `listType` | string | `bestsellers` | `bestsellers`, `new-releases` | List for slugs only. |
| `maxItemsPerCategory` | integer | `100` | 1 to 100 | Ranks saved per category, from rank 1. |
| `includeSubcategories` | boolean | `false` | boolean | Walk child categories linked from each list page. |
| `maxCategories` | integer | `20` | 1 to 5000 | Category ceiling for a walk, start categories counted. |
| `language` | string | `local` | `local`, `en` | Marketplace language or Amazon's English view. |
| `debug` | boolean | `false` | boolean | Log each request with size and time. |

Direct synchronous API example (`maxTotalChargeUsd`, `memory` and `timeout` go in the URL query string):

```bash
curl -sS -X POST \
  "https://api.apify.com/v2/acts/benthepythondev~amazon-bestsellers-scraper/run-sync-get-dataset-items?maxTotalChargeUsd=0.00305&memory=512&timeout=300" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"categoryUrls":[],"categories":["electronics"],"marketplace":"com","listType":"bestsellers","maxItemsPerCategory":2,"includeSubcategories":false,"maxCategories":20,"language":"local","debug":false}'
```

## What does a live run return?

Live runs on 2026-12-30 on build `1.0.8`, 512 MB (run ids and datasets in [references/actor-inputs.md](references/actor-inputs.md)):

- Run `nZtbOjyMPCVGqcZQB` (dataset `p6QahnE9HIKVB7vpo`, cap `$0.00405`): 3 rows from Headphones & Earbuds in 4.5 seconds and 1 request: rank 1 `B0HJB69GJL` Apple AirPods 5 at `$129.00`, rank 2 `B0FQFB8FMG` AirPods Pro 3 at `$199.99`, rank 3 `B0D7FVQ1ZB` Apple EarPods (Lightning) at `$15.00`. Charged 1 start and 3 product events.
- Run `cGjCbxdwaPiZuoULJ` (dataset `vWsPDTpSP1gNmSaIj`): `categoryUrls: []`, `categories: ["electronics"]`, `maxItemsPerCategory: 2`, 2 rows (`B08JHCVHTY` `$11.99`, `B0DCH8VDXF` `$19.00`), finished in 1 request.
- Run `rjZgHvgOFNBb5Llxk` (dataset `wn1ba3XSlpco7bbvJ`): `listType: "new-releases"`, `maxItemsPerCategory: 2`, 2 rows (`B0HCVX8XHV` `$19.79`, `B0HJB69GJL` `$129.00`), finished in 1 request.
- Run `KnMbECjvmb7i0mv1v` (dataset `jNqGeJab5skdwfMbE`): `includeSubcategories: true`, `maxCategories: 4`, `maxItemsPerCategory: 2`, 8 rows from 4 categories in 4 requests.
- Run `lXgFtE1kQqq9les6m` (dataset `8f1dja0U2agfMbKdz`): `marketplace: "de"`, `categories: ["kitchen"]`, 2 rows with `currency: "EUR"` and null prices, finished in 2 requests.
- Run `gFKuX57WSUWChpdeD` (dataset `DB9BvQnUy7VgSpoI6`): bundled CLI with `--category electronics --max-items-per-category 2 --min-price 10 --sort price-asc`, cap `$0.00305`, 2 sorted rows, finished in 3.4 seconds.
- Empty and invalid runs `k5Pu88CI09YqwCydr`, `wzsi4cC17Uv2Z0V13`, `HhKL8y7prZWzcInvd` and `FRUOLzbejZXSKk5IR` show the sentinel row, fallback note and `no_results` behavior described above.

Commit-ready inputs and live outputs are in `examples/`. The 12 batch verification runs together billed 29 product events (2 of them `no_results` rows) and 12 start events, about `$0.0296` on Free rates; the account's run pricing was Bronze (`$0.0009` per product, `$0.0000475` per start).

## Workflow

1. Confirm the task needs Amazon category ranking data (Best Sellers or New Releases) and not keyword search or product detail pages.
2. Pick links or slugs on the target marketplace. Pass `"categoryUrls": []` when using slugs so the schema default does not add Headphones.
3. Run `--dry-run` first. Check resolved targets, row estimate and `maxTotalChargeUsd`, then state the estimate before the first paid run.
4. Run live with the cap. Add `--include-subcategories --max-categories N` only when a category tree is needed, and keep `maxCategories` bounded because each category can save up to 100 rows.
5. Filter and sort locally, and keep `categoryUrl`, `asin`, `rank`, `price`, `currency` and `scrapedAt` with stored extracts.
6. For monitoring, save the input as an Apify Task or run on a schedule and diff rows by `categoryUrl` and `asin`.

## References

- [references/actor-inputs.md](references/actor-inputs.md): all 9 inputs, schema defaults, legacy aliases, target parsing, fetch and retry rules, live pricing tiers, cost math, Standby HTTP API and the 12 dated live runs.
- [references/output-fields.md](references/output-fields.md): all 21 fields, null and type rules, live sample rows, the `no_results` sentinel row and the `SUMMARY` record.
- [references/amazon-notes.md](references/amazon-notes.md): Amazon page mechanics, anti-bot routes, marketplace slugs, unsupported lists, robots.txt and terms notes, related Actors and official links.
- [examples/input-headphones-top3.json](examples/input-headphones-top3.json), [examples/input-electronics-slug.json](examples/input-electronics-slug.json), [examples/input-electronics-new-releases.json](examples/input-electronics-new-releases.json), [examples/input-electronics-subcategories.json](examples/input-electronics-subcategories.json), [examples/input-de-kitchen.json](examples/input-de-kitchen.json), [examples/input-invalid-slug.json](examples/input-invalid-slug.json): runnable inputs.
- [examples/real-sample-output.json](examples/real-sample-output.json), [examples/slug-sample-output.json](examples/slug-sample-output.json), [examples/new-releases-sample-output.json](examples/new-releases-sample-output.json), [examples/subcategories-sample-output.json](examples/subcategories-sample-output.json), [examples/de-sample-output.json](examples/de-sample-output.json), [examples/invalid-sample-output.json](examples/invalid-sample-output.json): live outputs.

## Attribution

Built by Ben ([benthepythondev on Apify](https://apify.com/benthepythondev)). Live Actor, pricing and input schema: [Amazon Bestsellers Scraper: Full Top 100 + ASINs, No Login](https://apify.com/benthepythondev/amazon-bestsellers-scraper). Markdown twin: [amazon-bestsellers-scraper.md](https://apify.com/benthepythondev/amazon-bestsellers-scraper.md). MCP endpoint: [mcp.apify.com](https://mcp.apify.com/?tools=benthepythondev/amazon-bestsellers-scraper). Related Actors checked live on 2026-12-30: [Amazon Product Scraper](https://apify.com/benthepythondev/amazon-product-scraper), [Amazon Search Scraper](https://apify.com/benthepythondev/amazon-search-scraper), [eBay Scraper](https://apify.com/benthepythondev/ebay-scraper), [Walmart Scraper](https://apify.com/benthepythondev/walmart-scraper), [BestBuy Scraper](https://apify.com/benthepythondev/bestbuy-scraper), [Ecommerce Price Monitor](https://apify.com/benthepythondev/ecommerce-price-monitor).
