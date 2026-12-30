# Actor inputs, pricing and live runs

Actor `benthepythondev/amazon-bestsellers-scraper` (id `ctlIcVonNrSQZPr7M`), latest build `1.0.8` (`GcdtsbBL51emEq3HT`, finished `2026-12-18T13:22:44.546Z`). Live Store record read on 2026-12-30: public, listed, not deprecated, categories `ECOMMERCE`, `LEAD_GENERATION`, `AUTOMATION`, `LIMITED_PERMISSIONS`, run permissions `datasets.write`.

## Input schema (9 optional keys)

| Key | Type | Default / prefill | Bounds | Meaning |
| --- | --- | --- | --- | --- |
| `categoryUrls` | array of strings | default and prefill `["https://www.amazon.com/Best-Sellers-Electronics-Headphones-Earbuds/zgbs/electronics/172541"]` | `maxItems` 20 | Amazon Best Sellers or New Releases links. The link decides marketplace and list. The top-level `/gp/bestsellers/` page lists no products itself. |
| `categories` | array of strings | none | `maxItems` 20 | Slugs as in the Amazon link, for example `electronics`, `beauty` or `electronics/172541`. Uses `marketplace` and `listType`. |
| `marketplace` | string enum | `com` | `com`, `co.uk`, `de`, `fr`, `it`, `es`, `ca`, `co.jp` | Marketplace for slugs. Links carry their own marketplace. Prices stay in the marketplace currency. |
| `listType` | string enum | `bestsellers` | `bestsellers`, `new-releases` | List for slugs. Movers & Shakers, Most Wished For and Gift Ideas are not offered. |
| `maxItemsPerCategory` | integer | `100` | 1 to 100 | Ranks saved per category, from rank 1. Amazon lists at most 100. |
| `includeSubcategories` | boolean | `false` | boolean | Also reads child categories linked from each category page, level by level, until `maxCategories`. |
| `maxCategories` | integer | `20` | 1 to 5000 | Category ceiling for a subcategory walk, start categories counted. |
| `language` | string enum | `local` | `local`, `en` | `local` uses the marketplace language. `en` asks for Amazon's English view. |
| `debug` | boolean | `false` | boolean | Logs every request with its size and time. |

The Actor source also reads legacy input names of `junglee/amazon-bestsellers`: `maxItemsPerStartUrl`, `depthOfCrawl` (a value above 1 turns on the subcategory walk) and `maxItems`. They are not in the schema; pass the schema keys above.

## Schema defaults and the main trap

Apify injects the schema defaults into stored run input before the Actor starts. `categoryUrls` has a default pointing at Headphones & Earbuds on amazon.com, so a run that passes `categories` without `categoryUrls` reads the default category too.

- Run `TcyoeBBupHChlCaB2` sent `{"categories":["electronics"],"marketplace":"com","maxItemsPerCategory":2}`. Its stored `INPUT` record carries the injected `categoryUrls` default. The run returned 3 rows: 2 from `electronics` (`B08JHCVHTY` 11.99, `B0DCH8VDXF` 19.00) and 1 from the injected Headphones category (`B0HJB69GJL` 129.00), then stopped at `charge_limit` with `categories_not_read: 1`.
- Run `xy1YC0aQ1AuPMT1fv` sent `listType: new-releases` with `categories: ["electronics"]` and omitted `categoryUrls`. It returned 2 bestsellers Headphones rows (`B0HJB69GJL`, `B0FQFB8FMG`) and 1 new-releases Electronics row (`B0HCVX8XHV`) before the cap stopped it.
- Run `cGjCbxdwaPiZuoULJ` sent `categoryUrls: []` with `categories: ["electronics"]`. It returned exactly 2 Electronics rows and finished.
- Run `rjZgHvgOFNBb5Llxk` sent `categoryUrls: []` with `categories: ["electronics"]`, `listType: "new-releases"`. It returned 2 new-releases rows and finished.

The bundled CLI always sends both `categoryUrls` and `categories` explicitly, so slug runs do not pick up the default category.

Empty and invalid targets behave differently again:

- `{}` (`k5Pu88CI09YqwCydr`) receives the schema default Headphones link and `maxItemsPerCategory: 100`. With a cap of `$0.00106` it saved 1 row and stopped with `charge_limit`. A full default run saves 100 rows for about `$0.10005` on Free.
- `{"categoryUrls":[],"categories":[]}` (`wzsi4cC17Uv2Z0V13`) has explicit empty arrays, so the source fallback runs: `SUMMARY.notes` says `No category in the input; reading the sample category amazon.com electronics/172541.` Same sample category as the Headphones link.
- `{"categoryUrls":["https://www.amazon.com/dp/B0FQFB8FMG"]}` (`FRUOLzbejZXSKk5IR`) and `{"categories":["not a slug!"],"categoryUrls":[]}` (`HhKL8y7prZWzcInvd`) skip the invalid target. Both runs end `SUCCEEDED` with status message `Nothing to read: give Amazon Best Sellers links or category slugs such as electronics.`, one dataset row `{"status":"no_results","message":"The run finished and found no results for this input."}`, no `SUMMARY` record (HTTP 404), and charged events `apify-actor-start: 1`, `apify-default-dataset-item: 1`. The sentinel row is billed as one product event even though the Actor README says invalid links cost nothing.

## Target parsing and limits

- Links must be on `amazon.com`, `amazon.co.uk`, `amazon.de`, `amazon.fr`, `amazon.it`, `amazon.es`, `amazon.ca` or `amazon.co.jp`. The path must contain `zgbs`, `gp/bestsellers`, `gp/new-releases`, `new-releases` or `bestsellers`, followed by an optional slug and optional numeric node. Canonical page URL is `https://www.amazon.<marketplace>/gp/<listType>/<slug>[/<node>]`.
- Slugs follow `[A-Za-z0-9_-]+` optionally followed by `/digits`. Invalid slugs are skipped with a note in the Actor and rejected before spending by the CLI.
- Movers & Shakers, Most Wished For and Gift Ideas links are skipped with a note.
- At most 20 `categoryUrls` and 20 `categories` per run. `maxItemsPerCategory` is clamped at 100; `maxCategories` at 5000.
- A category read requests page 1 and page 2 of the list. Ranks 31 to 50 per page are returned by Amazon's own `nextPage` POST path. Four requests return the full top 100 of one category. Up to 3 categories are read side by side (`SIDE_BY_SIDE = 3`).
- Each request tries 6 times with a new session after a captcha or error. After more than 3 strikes the run switches route: direct, then Apify datacenter proxy, then Apify residential proxy in the marketplace country. Captchas are never solved.
- The Actor reserves `min(75, timeout / 5)` seconds before the run timeout and stops with `time_limit`. `maxTotalChargeUsd` stops the run with `charge_limit` and saves rows already read. Progress is stored under key `PROGRESS`; a resurrected run skips ASINs already saved in a category.
- `SUMMARY` in the default key-value store: `categories_read`, `exported`, `products_per_category`, `empty`, `not_found`, `unread`, `categories_not_read`, `requests`, `notes`, `stop_reason` (`finished`, `charge_limit`, `time_limit` or `aborted`).

## Live pricing (checked 2026-12-30)

`PAY_PER_EVENT`, effective since `2026-10-20T22:38:46.842Z`, one pricing record only:

| Apify plan | Per saved product (`apify-default-dataset-item`) | Actor Start per GB, min 1 event (`apify-actor-start`) | 2 rows at 512 MB | 3 rows at 512 MB | 100 rows at 512 MB |
| --- | ---: | ---: | ---: | ---: | ---: |
| Free | `$0.001` | `$0.00005` | `$0.00205` | `$0.00305` | `$0.10005` |
| Bronze | `$0.0009` | `$0.0000475` | `$0.0018475` | `$0.0027475` | `$0.0900475` |
| Silver | `$0.00085` | `$0.000045` | `$0.001745` | `$0.002595` | `$0.085045` |
| Gold | `$0.0008` | `$0.0000425` | `$0.0016425` | `$0.0024425` | `$0.0800425` |
| Platinum | `$0.0008` | `$0.0000425` | `$0.0016425` | `$0.0024425` | `$0.0800425` |
| Diamond | `$0.0008` | `$0.0000425` | `$0.0016425` | `$0.0024425` | `$0.0800425` |

The public Store API record lists FREE through GOLD. The authenticated owner record also lists PLATINUM and DIAMOND at the Gold rate. The Store markdown twin shows `from $0.80 / 1,000 products`. Memory is allowed from 256 to 1024 MB, so the start event is always one event (`ceil(memory / 1024)` with minimum 1). Default run memory is 512 MB and default timeout is 3600 seconds. The bundled CLI sends `memory=512` and adds a `$0.001` buffer to the worst-case Free estimate, so 2 rows send `maxTotalChargeUsd=0.00305` and 3 rows send `0.00405`. With `includeSubcategories` the worst case is `maxCategories * maxItemsPerCategory` rows; the CLI estimates that upper bound.

A run that saves no real products still bills the start event. When it reads nothing at all, the `no_results` sentinel row adds one product event: `$0.00105` on Free for an invalid target (`HhKL8y7prZWzcInvd`, `FRUOLzbejZXSKk5IR`).

## Standby HTTP mode

Live metadata on 2026-12-30: `isEnabled: true`, `url: https://benthepythondev--amazon-bestsellers-scraper.apify.actor`, single tenant, `maxRequestsPerActorRun: 4`, `desiredRequestsPerActorRun: 3`, `idleTimeoutSecs: 300`, build `latest`, `memoryMbytes: 1024`.

- POST JSON or GET query fields, authenticated with `Authorization: Bearer <APIFY_TOKEN>`. A request without a token answers HTTP 401 `api-token-missing` (verified).
- Accepted fields: `categoryUrls`, `categories`, `marketplace`, `listType`, `maxItemsPerCategory`, `maxItemsPerStartUrl`, `maxItems`, `language`. Query values are merged under the JSON body, and the body wins.
- One request answers at most 20 rows (`MAX_ROWS = 20`). Only HTTP 200 with rows is the charged answer; the handler calls `Actor.charge` with the product event for `len(body)` rows. The live Standby run below recorded 1 start event and 0 dataset-item events in `chargedEventCounts`.
- Answers: HTTP 400 `invalid_input` for a missing target (empty body included) or invalid field; HTTP 404 `no_results` when Amazon answers 404 or lists no products for every target; HTTP 502 `upstream_error` when Amazon refused; HTTP 504 `upstream_timeout` after 50 seconds. None of those are charged.
- A top-level `/gp/bestsellers/` link is rejected with HTTP 400 because it lists no products.
- Live Standby request on 2026-12-30: POST `{"categories":["electronics"],"categoryUrls":[],"maxItemsPerCategory":2}` answered HTTP 200 in 5.42 seconds with 2 rows (`B08JHCVHTY` `$11.99`, `B0DCH8VDXF` `$19.00`), each with 21 keys. Rows are returned in the HTTP response and not saved to the default dataset. The Standby run `JUhC3tfwrn4BlFZaP` ended `SUCCEEDED` after the 300-second idle timeout with `chargedEventCounts` `{"apify-actor-start": 1, "apify-default-dataset-item": 0}`, an empty default dataset (`ghFgSYlsEq1kz1Ygp`) and `$0.0177` in 1024 MB idle compute usage.

## Verified live runs (2026-12-30, build 1.0.8, memory 512 MB)

| Run | Dataset | Input changes | Cap | Result | Charged events |
| --- | --- | --- | ---: | --- | --- |
| `nZtbOjyMPCVGqcZQB` | `p6QahnE9HIKVB7vpo` | Headphones & Earbuds link, `maxItemsPerCategory: 3` | `$0.00405` | 3 rows, finished, 4.5 s, 1 request | 1 start, 3 products |
| `TcyoeBBupHChlCaB2` | `KKcCal4hYsqoO7kKA` | `categories:["electronics"]` without `categoryUrls` | `$0.00305` | 3 rows from 2 categories (default injected), `charge_limit` | 1 start, 3 products |
| `xy1YC0aQ1AuPMT1fv` | `UZjFEUz9qN5fguIDw` | `new-releases` slug without `categoryUrls` | `$0.00305` | 3 rows: 2 default bestsellers + 1 new-releases, `charge_limit` | 1 start, 3 products |
| `cGjCbxdwaPiZuoULJ` | `vWsPDTpSP1gNmSaIj` | `categoryUrls:[]`, `categories:["electronics"]`, 2 items | `$0.00305` | 2 rows, finished, 1 request | 1 start, 2 products |
| `rjZgHvgOFNBb5Llxk` | `wn1ba3XSlpco7bbvJ` | same with `listType:"new-releases"` | `$0.00305` | 2 rows, finished, 1 request | 1 start, 2 products |
| `KnMbECjvmb7i0mv1v` | `jNqGeJab5skdwfMbE` | `includeSubcategories:true`, `maxCategories:4`, 2 items | `$0.00905` | 8 rows from 4 categories, finished, 4 requests | 1 start, 8 products |
| `lXgFtE1kQqq9les6m` | `8f1dja0U2agfMbKdz` | `marketplace:"de"`, `categories:["kitchen"]`, 2 items | `$0.00305` | 2 rows, EUR, German locale, finished | 1 start, 2 products |
| `HhKL8y7prZWzcInvd` | `lwvfKBcRr46dymBks` | `categories:["not a slug!"]`, `categoryUrls:[]` | `$0.00205` | `SUCCEEDED`, one `no_results` row, no `SUMMARY` | 1 start, 1 product |
| `k5Pu88CI09YqwCydr` | `kiPlnXKDy9LUEeszt` | `{}` | `$0.00106` | 1 Headphones row, `charge_limit` | 1 start, 1 product |
| `wzsi4cC17Uv2Z0V13` | `qzugGbcXToWR3KEQR` | `{"categoryUrls":[],"categories":[]}` | `$0.00106` | 1 sample-category row, `charge_limit`, fallback note in `SUMMARY` | 1 start, 1 product |
| `FRUOLzbejZXSKk5IR` | `bLvkKDkqsD9vrIvN2` | product link `/dp/B0FQFB8FMG` | `$0.00106` | `SUCCEEDED`, one `no_results` row, no `SUMMARY` | 1 start, 1 product |
| `gFKuX57WSUWChpdeD` | `DB9BvQnUy7VgSpoI6` | bundled CLI: `--category electronics --max-items-per-category 2 --min-price 10 --sort price-asc` | `$0.00305` | 2 rows sorted by price, finished, 3.4 s | 1 start, 2 products |

The 12 batch runs above charged 29 product events (including 2 `no_results` sentinel rows) and 12 start events: about `$0.0296` at Free rates and `$0.0267` at the account's Bronze rates (`$0.0009` per product, `$0.0000475` per start event). Platform compute usage is separate from these pay-per-event charges; the standalone Standby run above added about `$0.0177` in compute usage.
