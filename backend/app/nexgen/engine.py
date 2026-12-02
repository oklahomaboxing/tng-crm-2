"""Deterministic quantities and safety gates; no diagnosis, dosing inference or commission input."""

from datetime import datetime, date, timedelta
from decimal import Decimal, ROUND_CEILING
import json
from zoneinfo import ZoneInfo

DISCLOSURE = "NexGen is an Herbalife independent distributor and may earn compensation from purchases. Products are optional. Recommendations are not medical advice; regular food alternatives are available."
ALTERNATIVES = [
    "Plan regular meals using foods you already tolerate.",
    "Discuss affordable protein, grain, fruit and vegetable options with a qualified nutrition professional.",
    "Water and ordinary foods can be considered without purchasing supplements.",
]
ALIASES = {
    "dairy": "milk",
    "lactose": "milk",
    "peanuts": "peanut",
    "nuts": "tree nut",
    "tree nuts": "tree nut",
    "eggs": "egg",
    "wheat": "wheat",
    "gluten": "gluten",
    "soybeans": "soy",
    "soya": "soy",
    "fish": "fish",
    "shellfish": "shellfish",
    "sesame": "sesame",
}


def adult(member, today=None):
    born = member.date_of_birth
    if not born:
        return False
    born = born.date() if isinstance(born, datetime) else born
    today = today or datetime.now(ZoneInfo("America/Chicago")).date()
    return (
        born <= today
        and today.year - born.year - ((today.month, today.day) < (born.month, born.day))
        >= 18
    )


def review_required(member, request):
    return (
        not adult(member)
        or request.professional_review_required
        or request.pregnant_or_nursing
        or request.takes_medication
        or request.medical_condition
    )


ALLERGEN_TERMS = {
    "milk": ["milk", "whey", "casein", "lactose", "cream", "cheese"],
    "tree nut": [
        "almond",
        "hazelnut",
        "walnut",
        "cashew",
        "pecan",
        "pistachio",
        "macadamia",
        "brazil nut",
        "tree nut",
    ],
    "peanut": ["peanut", "groundnut"],
    "soy": ["soy", "soya"],
    "gluten": ["wheat", "barley", "rye", "spelt", "malt", "gluten"],
    "wheat": ["wheat", "spelt", "semolina"],
    "egg": ["egg"],
    "shellfish": ["shellfish", "shrimp", "prawn", "crab", "lobster"],
    "sesame": ["sesame", "tahini"],
}


def normalized(value):
    return ALIASES.get(value.lower().strip(), value.lower().strip())


def eligible(product, request, now):
    if not product.active:
        return "Product is inactive"
    if product.verified_at > now or product.verified_at < now - timedelta(days=30):
        return "Catalog verification is older than 30 days; re-verification required"
    if not product.professional_review_evidence:
        return "Professional review evidence is missing"
    ingredients = product.ingredients.lower()
    allergens = [normalized(v) for v in json.loads(product.allergens)]
    for allergen in request.allergens:
        check = normalized(allergen)
        if any(
            term in ingredients or any(term in declared for declared in allergens)
            for term in ALLERGEN_TERMS.get(check, [check])
        ):
            return "Excluded by declared allergen screening"
    if any(v in ingredients for v in request.avoid_ingredients):
        return "Excluded by ingredient preference"
    if not set(request.dietary_requirements).issubset(
        set(json.loads(product.dietary_tags))
    ):
        return "Dietary requirements are not verified for this variant"
    if not product.ingredients or not product.servings_per_container:
        return "Verified label information is incomplete"
    return None


def generate_list(member, request, products, now=None):
    now = now or datetime.utcnow()
    by_id = {p.id: p for p in products}
    result = {
        "kind": "internal_shopping_list",
        "external_cart_synced": False,
        "disclosure": DISCLOSURE,
        "items": [],
        "excluded": [],
        "alternatives": ALTERNATIVES,
        "budget_cents": request.budget_cents,
        "verified_product_subtotal_cents": 0,
        "estimated_total_cents": None,
        "currency": "USD",
        "tax_shipping_included": False,
        "generation_source": "verified_catalog_rules",
        "all_prices_verified": False,
        "notice": "Review labels and quantities with a qualified professional. Verify current prices at checkout. No product treats or prevents disease.",
    }
    if request.supplement_free or review_required(member, request):
        result["notice"] = (
            "No automated product recommendations. Supplement-free guidance only; professional review is required before considering products."
        )
        result["professional_review_required"] = not request.supplement_free
        return result
    result["professional_review_required"] = False
    seen = set()
    selected_families = set()
    remaining = request.budget_cents
    selections = request.selections
    if not selections and request.auto_recommend:
        from .schemas import Selection

        safe = [
            p
            for p in products
            if request.program in json.loads(p.programs)
            and not eligible(p, request, now)
            and (
                not request.preferred_flavors
                or p.flavor.lower() in request.preferred_flavors
            )
        ]
        safe.sort(
            key=lambda p: (
                Decimal(p.price_cents) / Decimal(p.servings_per_container)
                if p.price_cents is not None
                else Decimal("Infinity")
            )
        )
        families = set()
        selections = []
        for p in safe:
            if p.family in families:
                continue
            families.add(p.family)
            selections.append(
                Selection(
                    product_id=p.id, daily_servings=Decimal(p.plan_daily_servings)
                )
            )
            if len(selections) >= 3:
                break
        result["generation_source"] = "verified_catalog_recommendations"
    for selection in selections:
        if selection.product_id in seen:
            continue
        seen.add(selection.product_id)
        product = by_id.get(selection.product_id)
        if not product:
            result["excluded"].append(
                {
                    "product_id": selection.product_id,
                    "reason": "Product not found in the verified catalog",
                }
            )
            continue
        reason = eligible(product, request, now)
        if reason:
            result["excluded"].append({"product_id": product.id, "reason": reason})
            continue
        if product.family in selected_families:
            result["excluded"].append(
                {
                    "product_id": product.id,
                    "reason": "Choose one flavor per product family to avoid stacking servings",
                }
            )
            continue
        candidates = [product]
        if request.allow_substitutions:
            candidates += [
                p
                for p in products
                if p.id != product.id
                and p.family == product.family
                and not eligible(p, request, now)
            ]
        options = []
        for candidate in candidates:
            if (
                request.preferred_flavors
                and candidate.flavor.lower() not in request.preferred_flavors
            ):
                continue
            if selection.daily_servings > Decimal(candidate.max_daily_servings):
                continue
            count = int(
                (
                    Decimal(request.supply_days)
                    * selection.daily_servings
                    / Decimal(candidate.servings_per_container)
                ).to_integral_value(rounding=ROUND_CEILING)
            )
            cost = (
                candidate.price_cents * count
                if candidate.price_cents is not None
                else None
            )
            if remaining is not None and (cost is None or cost > remaining):
                continue
            options.append((candidate, count, cost))
        if not options:
            result["excluded"].append(
                {
                    "product_id": product.id,
                    "reason": "No verified option fits the budget and label serving limit",
                }
            )
            continue
        chosen = (
            min(options, key=lambda o: o[2] if o[2] is not None else float("inf"))
            if request.allow_substitutions
            else options[0]
        )
        p, count, cost = chosen
        selected_families.add(p.family)
        result["items"].append(
            {
                "product_id": p.id,
                "sku": p.sku,
                "name": p.name,
                "flavor": p.flavor,
                "ingredients": p.ingredients,
                "allergens": json.loads(p.allergens),
                "daily_servings": str(selection.daily_servings),
                "servings_per_container": p.servings_per_container,
                "quantity": count,
                "unit_price_cents": p.price_cents,
                "line_total_cents": cost,
                "verified_at": p.verified_at.isoformat() + "Z",
                "source_url": p.source_url,
                "product_url": p.product_url,
                "substituted": p.id != product.id,
            }
        )
        if cost is not None:
            result["verified_product_subtotal_cents"] += cost
            if remaining is not None:
                remaining -= cost
    if not result["items"]:
        result["notice"] = "No eligible verified products matched your program, preferences and budget. No products or external cart were created. Supplement-free alternatives are available."
    result["all_prices_verified"] = bool(result["items"]) and all(
        i["line_total_cents"] is not None for i in result["items"]
    )
    result["budget_remaining_cents"] = remaining
    if result["items"] and not result["all_prices_verified"]:
        result[
            "notice"
        ] += " Some prices are unavailable; the subtotal covers only priced items."
    return result
