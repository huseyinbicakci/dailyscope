# Daily Scope Türkiye Data Sources

This repository supports **publisher-authorized CSV product feeds**. The GitHub Actions runner reads one feed per line from the repository secret `PRODUCT_FEED_URLS`:

```text
provider|https://publisher-authorized-feed-url
awin|https://publisher-authorized-feed-url
```

Use only a feed URL issued to the Daily Scope publisher account, with permission to retrieve and process its product data. Do not paste credentials or signed feed URLs into source code, issues, pull requests, or chat. Store them in GitHub Actions repository secrets.

## Supported import fields

The importer accepts common CSV headers for:
- Product URL: `aw_deep_link`, `deep_link`, `product_url`, `product_link`, `link`, `url`
- Product name: `product_name`, `name`, `title`
- Brand: `brand_name`, `brand`, `manufacturer`
- Price: `search_price`, `price`, `sale_price`, `current_price`
- Currency: `currency`, `currency_code`
- Image: `aw_image_url`, `image_url`, `image`, `image_link`
- Category: `merchant_product_category_path`, `category`, `category_name`

Unknown feed formats may need a small field mapping update. The importer uses HTTPS, checks public host resolution, limits downloads to 50 MB, and follows a maximum of five redirects.

## Provider readiness (Turkey)

### Trendyol Affiliate / Influencer
The official influencer program describes creating product links from the Trendyol app and sharing them on social channels. This is **not documented as a public, general-purpose product catalogue API or CSV feed**. Do not use Trendyol Marketplace seller APIs for consumer catalogue discovery: those APIs are for sellers/marketplace partners managing their own store operations. Add Trendyol products through an official export/feed if Trendyol grants one, or through a permitted manual/product-link workflow.

Official pages:
- https://www.trendyol.com/s/trendyol-affiliate-programi
- https://influencer.trendyol.com/
- https://developers.trendyol.com/

### Hepsiburada
The public developer portal documents marketplace integration APIs for merchants (catalogue, stock, orders and related seller operations). It is not evidence of an open affiliate product-search feed for publishers. Only connect a feed/API explicitly granted for the Daily Scope publisher use case.

Official portal: https://developers.hepsiburada.com/tr/

### Amazon Türkiye
Amazon Türkiye has a separate Associates program. The current Amazon Creators API is the successor to PA-API 5.0. API access requires enrollment in the relevant marketplace, qualifying sales/eligibility, registration and credentials. Do not implement the deprecated PA-API 5.0. When Daily Scope has access, add the official Creators API adapter using credentials stored as GitHub Secrets and follow the Turkish marketplace license.

Official pages:
- https://gelirortakligi.amazon.com.tr/
- https://gelirortakligi.amazon.com.tr/help/operating/policies
- https://affiliate-program.amazon.com/creatorsapi/docs/

### Awin
Awin can be used where Daily Scope has joined the advertiser programme and the advertiser grants a product feed. The new Explore Products UI does not itself provide a downloadable bulk feed URL. Generate a publisher-authorized feed in Awin's feed tooling and store its URL in `PRODUCT_FEED_URLS` or the legacy `AWIN_FEED_URL` secret.

## GitHub secret

Create/update this repository secret:
- Name: `PRODUCT_FEED_URLS`
- Value: one line per feed, formatted as `provider|https://... `

Example (placeholder only; do not use as a real URL):
```text
awin|https://publisher-feed.example/authorized.csv
```

The six-hour GitHub Actions job imports configured feeds into Supabase `ds_products` and records price observations in `ds_price_observations`. A successful workflow with no configured feeds does not discover new products; it only refreshes already registered product URLs where structured Product JSON-LD is available.

No retailer login scraping, credential sharing, CAPTCHA bypass, or unauthorized catalogue crawling is performed.
