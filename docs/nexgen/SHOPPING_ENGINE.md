# NexGen Nutrition — internal shopping-list engine

## Member experience

A prominent member-portal card offers **Generate my nutrition list** (when enabled) and **Shop NexGen Herbalife**. The direct store link always points to `https://nexgen.herbalife.com/en-us/u`, opens a new tab with noopener/noreferrer and displays the distributor compensation disclosure. It works independently of the optional shopping-list feature and does not transfer a cart or collect credentials/payment details.

The list wizard has three steps: goals/supply/budget/screening → optional flavor/product preferences → recommended list for review. Members may leave products unselected: a rule engine recommends up to three product families from currently verified, professionally reviewed catalog variants matching the selected program and dietary tags. Optional AI selects only pre-screened catalog IDs; model output cannot set price, servings, quantities or checkout instructions. AI never receives birth date, medical flags, member identity or allergy history. AI calls are opt-in, bounded to ten attempts per member/UTC month and disabled by default.

Supply options 7/30/60/90 days. Quantities use `ceil(days × plan daily servings / verified servings per container)` with Decimal arithmetic. AI-selected/rule-selected items use the administrator's verified plan serving amount; manually selected plan quantities cannot exceed the verified label limit. Only one flavor per product family is allowed to prevent stacking. No personalized supplement dosage or clinical nutrition prescription is inferred.

Budget logic uses integer cents, whole containers, known prices and optional cheaper screened same-family substitutions. Without permission, the selected flavor is preserved. Preferred flavors are honored. A bounded greedy selection prioritizes lower verified cost per serving; it is not a globally optimal diet planner. Unknown-priced items never become free or fit a budget silently. Subtotals exclude tax/shipping and unknown-priced items; no final checkout total is fabricated.

## Catalog verification

The production catalog starts EMPTY. No real Herbalife names, SKUs, serving counts, prices or benefit claims were invented. An administrator must enter authorized official label information for each flavor/SKU, ingredients, declared allergens, dietary tags, applicable reviewed program tags, servings per container, verified plan daily servings, label limit, optional retail USD price, official source and professional-review evidence. Record the qualified reviewer's identity/credentials and date in evidence. The application records the administrator's attestation; it does not independently validate a professional license or inspect an external label. Catalog records expire for recommendation purposes after 30 days and require re-verification.

Default source and product link policy permits only HTTPS on nexgen.herbalife.com without embedded credentials. No URL fetching, credential collection, private API probing, scraping or feed import occurs. Optional product-specific links must have been independently verified/authorized by the administrator. The app does not assert that such links are currently available for every product.

## Safety gates

Existing member birth date determines adult eligibility; an unknown date or age under 18 blocks all automated product recommendations and all AI selection. The catalog is hidden for those accounts. User attestation cannot override age. Pregnancy/nursing, medications, health conditions, uncertainty or professional-review flags also block automatic products. Supplement-free guidance is always available. No medical diagnosis, calorie prescription, disease claim or substitution for individual professional advice is produced.

Screening checks declared allergens (including common synonyms/ingredients such as whey/milk, tree nuts/almonds and wheat/gluten), avoided ingredients and verified dietary tags. This is conservative keyword screening, not a clinical allergy clearance or cross-contact guarantee. Users must check the current full label; severe allergies/uncertainty belong in professional review. Products are optional and profit/commission values never enter recommendation ranking.

## Saves, reorders and reminders

Lists belong to a member, retain immutable product/price/label snapshots, and start with review_required. Member approval acknowledges disclosure and current screening. A changed/expired catalog forces regeneration before approval. Reorders require a fresh completed safety screen, re-evaluate the current catalog and price, and create a NEW unapproved list. No past approval is reused.

Approval enables a button returning the fixed official storefront URL; it does not create checkout sessions or send a cart. The member manually selects quantities/flavors and completes the purchase there. Member-reported purchases are labeled unverified and are idempotent. Provider purchase confirmations and verified retail revenue remain null/unavailable. In-app replenishment reminders require opt-in and can be disabled; no SMS, email or other outbound reminders are sent.

Direct portal store clicks are navigation only, never sales. When the list feature is enabled the portal records a best-effort click event; failure to record never blocks the link. The list-specific storefront button also records a click after approval. These are recorded click intents, not confirmed storefront visits or purchases. Admin analytics distinguish generated lists, recommended item popularity over the recent 200 lists, list-specific clicks, member reports and due in-app reminders. Lists are not asserted to be complete AI nutrition programs or verified orders.

## Enable in approved development/staging

- Backend `NEXGEN_SHOPPING_ENABLED=1`; frontend `VITE_NEXGEN_SHOPPING_ENABLED=true`.
- Optional `NEXGEN_AI_ENABLED=1`, server `OPENAI_API_KEY`, `NEXGEN_AI_MODEL` (default gpt-4.1-mini). Never expose secrets to the frontend.
- Existing TNGOS JWT authentication and MemberAccount linking; admin catalog/analytics require the existing global admin role. Member lists never accept arbitrary member IDs. No Herbalife passwords/payment fields exist.
- Database migrations `f3a910b82c44` then `b8c41d6e092a`. The shared write-budget table is in the first revision. Inspect existing migration state before use; see social-growth/OPERATIONS.md.
- Admin navigation: `/#/nexgen-nutrition`. Members access the wizard from their portal. Default flags are off. The direct store hyperlink is independent and always available after the frontend change is released.

## Outstanding work

Authorized catalog/feed access and real verified products; actual professional review operations; region/customer-specific prices; product link validation with provider documentation; automated external cart transfer; order confirmations; clinical nutrition assessment and individualized professional programs; external reminder delivery; dedicated NexGen team entitlements and future multi-gym tenancy. No purchases, payments, subscriptions, publishing or production deployment were performed.
