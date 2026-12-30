# Amazon Best Sellers data notes

## How the Actor reads Amazon

Amazon Best Sellers and New Releases pages rank up to 100 products per category. A page renders 30 product cards and embeds `data-client-recs-list` with the ASINs and ranks of the 50 products on that page. Ranks 31 to 50 on each page come from the page's own `POST <data-acp-path>nextPage?page-type=zeitgeist&stamp=<stamp>` call with the remaining 20 list entries. Two list pages, each with its own cards call, return ranks 1 to 100 in four requests. A product whose card failed to load keeps its rank, ASIN and `/dp/<ASIN>` link from the embedded list.

Live behavior checked on 2026-12-30 (build 1.0.8):

- One request read the first 3 Headphones & Earbuds ranks in 4.5 seconds (`nZtbOjyMPCVGqcZQB`).
- Four categories with `maxItemsPerCategory: 2` took 4 requests and 8 rows (`KnMbECjvmb7i0mv1v`).
- Up to 3 categories are read side by side (`SIDE_BY_SIDE = 3`), so a 20-category walk is read in waves and 512 MB of memory is enough.
- Amazon lists fewer than 100 in some categories. The Actor's status message names each short category and its count. On the author's 2026-10-21 test, Camera & Photo listed ranks 1 to 46 and 51 to 100.
- An ASIN is saved once per category. A resurrected run skips ASINs already saved and stores progress under key `PROGRESS`.

## Anti-bot behavior

About one quick request in eight receives Amazon's captcha page. The Actor never solves it: it drops the session, opens a new one and asks again, up to 6 times per request. After more than 3 strikes on a route, the run moves from direct requests to Apify datacenter proxy and then to Apify residential proxy in the marketplace country (US, GB, DE, FR, IT, ES, CA, JP). Cookies set `i18n-prefs` to the marketplace currency. No Amazon login, cookie, proxy configuration or Amazon API key is required from the user. A valid Apify API token is required to run the Actor.

## Supported marketplaces and lists

| Marketplace | Host | Currency | Default category slug example |
| --- | --- | --- | --- |
| US | `amazon.com` | USD | `electronics`, `electronics/172541` (Headphones & Earbuds) |
| UK | `amazon.co.uk` | GBP | `electronics`, `kids` |
| Germany | `amazon.de` | EUR | `ce-de`, `kitchen`, `drugstore` |
| France | `amazon.fr` | EUR | `electronics`, `beauty` |
| Italy | `amazon.it` | EUR | `electronics` |
| Spain | `amazon.es` | EUR | `electronics` |
| Canada | `amazon.ca` | CAD | `electronics` |
| Japan | `amazon.co.jp` | JPY | `electronics` |

Each marketplace has its own slugs and localized category names. The German kitchen run `lXgFtE1kQqq9les6m` returned `category: "Küche, Haushalt & Wohnen"` and `categoryId: "kitchen"` with EUR prices. Links in `categoryUrls` carry their own marketplace and list type; `marketplace` and `listType` apply only to slugs. Copy a category link from the marketplace's Best Sellers page when a slug is uncertain.

Supported list types are Best Sellers (`/gp/bestsellers/`, `/zgbs/`) and New Releases (`/gp/new-releases/`, `/new-releases/`). Movers & Shakers, Most Wished For and Gift Ideas links are skipped with a note because Amazon shows visitors no products on those pages. The top-level `/gp/bestsellers/` page has no products itself; with `includeSubcategories: true` it starts a walk at every department it links.

## Limits and data caveats

- Ranks are capped at 100 per category by Amazon. A short category returns fewer rows and the status message names the count.
- Prices are those a visitor without a delivery address sees. The Actor does not accept a zip code or country, so prices that depend on location can differ from a logged-in shopper's view.
- Only list page data is returned: rank, ASIN, title, link, image, price, currency, offers count, rating, review count and category. Bullet points, seller, stock, variants, coupons and Best Sellers Rank in other categories are not read. Use the related [Amazon Product Scraper](https://apify.com/benthepythondev/amazon-product-scraper) or [Amazon Search Scraper](https://apify.com/benthepythondev/amazon-search-scraper) for keyword search and product detail pages.
- Ranks and prices move often. Two Electronics runs 4 minutes apart on 2026-12-30 returned different review counts for the same rank 1 ASIN. Store `scrapedAt` and compare snapshots by `categoryUrl` and `asin`.
- `language: "en"` asks for Amazon's English view on non-US marketplaces. Amazon translates only part of the titles, so the marketplace language is the default.
- A category that reads nothing returns the `no_results` sentinel row and still bills one product event plus the start event.

## Live page and robots probes (2026-12-30)

- `https://www.amazon.com/robots.txt`: HTTP 200, 7,947 bytes. It has a `User-agent: *` group and does not disallow `/gp/bestsellers` or `/gp/new-releases`. It disallows account and cart paths such as `/gp/cart`, `/gp/sign-in`, `/gp/product/e-mail-friend` and `/gp/customer-reviews/write-a-review.html`. No `Content-Signal` directive was present.
- `https://www.amazon.com/gp/bestsellers/electronics/172541`: HTTP 200 on 2026-12-30. Responses from the VPS varied: a 3,781-byte captcha page, a 452,345-byte HTML page and 119,854 compressed bytes via curl with a browser user agent. This matches the Actor note that about one quick request in eight gets the captcha page; the Actor drops the session and retries with new sessions and fallback proxy routes.
- `https://apify.com/benthepythondev/amazon-bestsellers-scraper`: HTTP 200.
- `https://apify.com/benthepythondev/amazon-bestsellers-scraper.md`: HTTP 200, pricing line `from $0.80 / 1,000 products`.
- `https://apify.com/benthepythondev`: HTTP 200.

## Terms and legal notes

The Actor reads public Amazon pages that anyone can open without an account and returns product data, not personal data. Amazon's Conditions of Use and your local law govern how you use the data. Check both before republishing rows or using them commercially. Prices and rankings are Amazon's, and this skill and Actor are independent of Amazon.

## Related Actors verified HTTP 200 on 2026-12-30

- [Amazon Product Scraper](https://apify.com/benthepythondev/amazon-product-scraper): products from Amazon keyword searches.
- [Amazon Search Scraper](https://apify.com/benthepythondev/amazon-search-scraper): Amazon search results.
- [eBay Scraper](https://apify.com/benthepythondev/ebay-scraper): eBay listings and search results.
- [Walmart Scraper](https://apify.com/benthepythondev/walmart-scraper): Walmart product search results.
- [BestBuy Scraper](https://apify.com/benthepythondev/bestbuy-scraper): Best Buy product listings.
- [Ecommerce Price Monitor](https://apify.com/benthepythondev/ecommerce-price-monitor): scheduled price tracking.

Official Apify references: [Actor page](https://apify.com/benthepythondev/amazon-bestsellers-scraper), [markdown twin](https://apify.com/benthepythondev/amazon-bestsellers-scraper.md), [MCP endpoint](https://mcp.apify.com/?tools=benthepythondev/amazon-bestsellers-scraper), [API tokens](https://console.apify.com/account/integrations), [Standby mode docs](https://docs.apify.com/platform/actors/running/standby), [REST API docs](https://docs.apify.com/api/v2).
