# Output fields

Each product row in the default dataset has 21 flat keys. The dataset schema declares all 21 fields and an `overview` table view (`rank`, `asin`, `title`, `price`, `currency`, `rating`, `reviewCount`, `category`, `marketplace`, `url`).

## Field map

| Group | Field | Type | Meaning and null rules |
| --- | --- | --- | --- |
| Identity | `rank` | integer or null | Position in the category list, 1 to 100, as Amazon numbers it. |
| Identity | `asin` | string | Amazon Standard Identification Number, always present. |
| Identity | `title` | string or null | Product title in the marketplace language, or Amazon's English view when `language` is `en`. |
| Identity | `url` | string | Clean product link `https://www.amazon.<marketplace>/dp/<ASIN>`, always present. |
| Aliases | `position` | integer or null | Same value as `rank`, for code written for `junglee/amazon-bestsellers`. |
| Aliases | `name` | string or null | Same value as `title`. |
| Aliases | `thumbnail` | string or null | Same value as `image`. |
| Pricing | `price` | number or null | First price on the card as a number; for a price range the lower end. Null when the card shows no price. |
| Pricing | `priceText` | string or null | Price as Amazon shows it, for example `$129.00` or `1.299,99 €`. |
| Pricing | `currency` | string | ISO currency code (`USD`, `GBP`, `EUR`, `CAD`, `JPY`). Falls back to the marketplace currency when the card has no price. |
| Pricing | `numberOfOffers` | integer or null | Offer count when the card shows `N offers from`. Null on most cards. |
| Reviews | `rating` | number or null | Average star rating, 0 to 5. Null on new products without ratings. |
| Reviews | `reviewCount` | integer or null | Number of ratings. Null on products without ratings. |
| Category | `category` | string or null | Category name as Amazon shows it, for example `Electronics`, `Headphones` or `Küche, Haushalt & Wohnen`. |
| Category | `categoryId` | string | Numeric browse node when the link has one (`172541`, `502394`, `1077068`, `281407`), otherwise the category slug (`electronics`, `kitchen`). |
| Category | `categoryUrl` | string | The list URL the row comes from, for example `https://www.amazon.com/gp/bestsellers/electronics`. |
| Category | `parentCategoryUrl` | string or null | For subcategories reached by `includeSubcategories`, the list URL that linked this category. Null for start categories. |
| Category | `listType` | string | `bestsellers` or `new-releases`. |
| Category | `marketplace` | string | `amazon.com`, `amazon.co.uk`, `amazon.de`, `amazon.fr`, `amazon.it`, `amazon.es`, `amazon.ca` or `amazon.co.jp`. |
| Media | `image` | string or null | Product image URL from the card. |
| Media | `scrapedAt` | string | UTC ISO timestamp when the row was saved, for example `2026-12-30T02:14:27.647099+00:00`. |

Field count is 21. `rank`, `asin` and `url` come from Amazon's rank list, so a product whose card did not load keeps them while title and price stay null.

## Types and null behavior verified live

- `price` is a JSON number, sometimes an integer (`129`, `19`) and sometimes a decimal (`11.99`, `199.99`). Use it for arithmetic and `priceText` for display.
- `currency` is always an ISO code. The actor README notes that `junglee/amazon-bestsellers` returns a symbol in its `currency`; here the symbol is in `priceText`.
- Nulls stay in the row. On the amazon.de kitchen run `lXgFtE1kQqq9les6m` (dataset `8f1dja0U2agfMbKdz`), both rows had `price: null`, `priceText: null` and `currency: "EUR"`; the first row is `B08HS6NF29` with `rating: 4.1` and `reviewCount: 1265`, and the second row had `rating: null` and `reviewCount: null`. The slug run `cGjCbxdwaPiZuoULJ` returned `B08JHCVHTY` at `$11.99` and `B0DCH8VDXF` at `$19.00`.
- In the Actor author's 2,793-row test on 2026-10-21, fill rates were: title, link, image, currency and category 100%; price 98.4%; rating and rating count 96.5%; offers 44%.
- `parentCategoryUrl` is null on start categories and points at the parent list on walked subcategories, for example `https://www.amazon.com/gp/bestsellers/electronics`.

## Live sample row

From run `nZtbOjyMPCVGqcZQB` on 2026-12-30 (`real-sample-output.json` has 3 rows, including rank 2 `B0FQFB8FMG` Apple AirPods Pro 3 at `$199.99` and rank 3 `B0D7FVQ1ZB` Apple EarPods at `$15.00`):

```json
{
  "rank": 1,
  "asin": "B0HJB69GJL",
  "title": "Apple AirPods 5 Wireless Earbuds with Active Noise Cancellation | Bluetooth Headphones, Personalized Spatial Audio, Live Translation, USB-C Charging Case, H2 Chip",
  "url": "https://www.amazon.com/dp/B0HJB69GJL",
  "image": "https://images-na.ssl-images-amazon.com/images/I/618C8GA55KL._AC_UL300_SR300,200_.jpg",
  "price": 129,
  "priceText": "$129.00",
  "currency": "USD",
  "numberOfOffers": null,
  "rating": 4.5,
  "reviewCount": 1467,
  "category": "Headphones",
  "categoryId": "172541",
  "categoryUrl": "https://www.amazon.com/gp/bestsellers/electronics/172541",
  "parentCategoryUrl": null,
  "listType": "bestsellers",
  "marketplace": "amazon.com",
  "position": 1,
  "name": "Apple AirPods 5 Wireless Earbuds with Active Noise Cancellation | Bluetooth Headphones, Personalized Spatial Audio, Live Translation, USB-C Charging Case, H2 Chip",
  "thumbnail": "https://images-na.ssl-images-amazon.com/images/I/618C8GA55KL._AC_UL300_SR300,200_.jpg",
  "scrapedAt": "2026-12-30T02:14:27.647099+00:00"
}
```

## No-results sentinel row

When a run finishes without saving any product and did not fail, the Actor pushes one row so an agent can tell "nothing found" from a failure:

```json
{
  "status": "no_results",
  "message": "The run finished and found no results for this input."
}
```

This row has 2 keys, not 21, is saved to the dataset, and is billed as one product event. It appears on invalid input such as `HhKL8y7prZWzcInvd` (`categories: ["not a slug!"]`) and `FRUOLzbejZXSKk5IR` (a product link instead of a Best Sellers link). Those runs also skip the `SUMMARY` record.

## Run summary record

The default key-value store holds `SUMMARY` with these keys:

| Key | Meaning |
| --- | --- |
| `categories_read` | Number of categories that finished reading. |
| `exported` | Products saved by this run. |
| `products_per_category` | Map of list URL to saved count for finished categories. |
| `empty` | List URLs that listed no products. |
| `not_found` | List URLs where Amazon answered 404. |
| `unread` | List URLs Amazon refused on every route. |
| `categories_not_read` | Categories still queued when the run stopped. |
| `requests` | Amazon requests made by the run. |
| `notes` | Skipped inputs and fallback notices, for example the sample category note on `wzsi4cC17Uv2Z0V13`. |
| `stop_reason` | `finished`, `charge_limit`, `time_limit` or `aborted`. |

When a run stops at `charge_limit`, `categories_not_read` can be above 0 while a partial row from the cut category is already in the dataset. Run `TcyoeBBupHChlCaB2` shows this with 3 rows and `categories_not_read: 1`.

## Standby response shape

The Standby HTTP mode returns the same 21-key rows as a JSON array, up to 20 rows per request, with `position`, `name`, `thumbnail` and `scrapedAt` already filled in. Error answers use `{"error": "invalid_input" | "no_results" | "upstream_error" | "upstream_timeout", ...}` with HTTP 400, 404, 502 or 504.
