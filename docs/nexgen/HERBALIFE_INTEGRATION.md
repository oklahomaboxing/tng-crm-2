# Herbalife Distributor Commerce integration investigation

Official storefront supplied by the distributor: https://nexgen.herbalife.com/en-us/u

## Verified in this development environment

A read-only HTTPS request to that exact public URL was attempted using the normal managed proxy. It was rejected with **CONNECT 403 (network-policy denial)** before a storefront response was received. This is not a Herbalife rejection and does not establish that Herbalife lacks integration support. No private APIs, authentication bypasses, scraping or transaction automation were attempted. No provider credentials or payment data were requested or stored.

**Automatic multi-product/flavor/quantity transfer is NOT verified and remains disabled.** The direct storefront hyperlink and internal shopping-list engine do not claim synchronization or referral-credit confirmation.

| Capability | Current evidence/status | Required before implementation |
| --- | --- | --- |
| Official commerce API | Unverified | Provider-issued public/partner documentation, access terms, supported scopes and app authorization |
| Product-specific deep links | Per-record administrator-verification only | Official stable product/variant URL rules and distributor attribution behavior |
| SKU/variant identifiers | No real catalog imported | Authorized catalog showing country, SKU, flavor and package/serving relationships |
| Prepopulated multi-item cart links | Unverified, disabled | Documented allowed format and support for multiple SKUs, quantities and flavors |
| Shareable carts/customer order links | Unverified | Distributor portal documentation, customer consent and link expiration behavior |
| Authorized checkout sessions | Unverified, disabled | Official API/SDK authorization; provider-owned payment handling |
| Referral attribution | Supplied storefront link used unchanged | Provider confirmation of distributor credit/cookie rules and reporting availability |
| Catalog feeds and retail pricing | Unverified | Authorized feed/license, currency/region/customer price rules and refresh policy |
| Purchase confirmation | Unavailable | Official signed webhooks or authorized order-status access, reconciliation and idempotency |

## Information needed from Herbalife/distributor support

1. Whether this distributor account and US storefront support an official developer/partner commerce integration.
2. Authorized catalog export/feed with SKU, flavor/variant IDs, ingredients/allergens, serving sizes/counts, public label URLs, consumer prices and timestamps.
3. Whether distributors may generate shareable customer carts/order links, including multi-item flavor/quantity support. Request an official documentation/sample link rather than inferring query parameters.
4. How distributor attribution is preserved across product links, shared carts and checkout; whether conversion reporting is accessible.
5. Allowed order confirmation integration, webhook signatures/scopes, rate limits, retention obligations and sandbox/test procedure.
6. Written confirmation that the planned integration is permitted for this account/use case.

Do not send distributor login credentials in chat or paste them into TNGOS. Store any future authorized integration secrets only in server-side secret management. Until the provider answers, use the reviewed internal list and fixed official storefront link. Real catalog verification is an operational prerequisite, not a reason to invent product data.
