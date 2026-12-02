import os
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch, Mock
import test_stabilization as support
from app.models import Member, User
from app.member_portal.models import MemberAccount
from app.auth import create_token
from app.nexgen.models import Product, ShoppingList, Activity, AIUsage

from app.nexgen.routes import router as nexgen_router

if not any(
    getattr(r, "path", None) == "/api/nexgen/catalog" for r in support.app.routes
):
    support.app.include_router(nexgen_router)


class NexGenTests(unittest.TestCase):
    headers = support.StabilizationTests.headers

    def setUp(self):
        support.StabilizationTests.setUp(self)
        self.env = patch.dict(
            os.environ,
            {
                "NEXGEN_SHOPPING_ENABLED": "1",
                "NEXGEN_AI_ENABLED": "0",
                "OPENAI_API_KEY": "",
            },
        )
        self.env.start()
        self.member.date_of_birth = datetime(1990, 1, 1)
        self.db.commit()
        self.root = "/api/nexgen"
        self.product_payload = {
            "sku": "TEST-NOT-A-REAL-PRODUCT",
            "name": "Fixture only product",
            "flavor": "Vanilla",
            "family": "fixture",
            "ingredients": "Fixture oats and vanilla ingredients",
            "allergens": [],
            "programs": ["balanced_meals", "training_support"],
            "dietary_tags": ["vegetarian"],
            "servings_per_container": "10",
            "plan_daily_servings": "1",
            "max_daily_servings": "2",
            "price_cents": 1000,
            "source_url": "https://nexgen.herbalife.com/en-us/u",
            "professional_review_evidence": "Fixture professional evidence for isolated automated tests only",
            "label_and_price_verified": True,
        }
        r = self.client.post(
            self.root + "/admin/catalog",
            headers=self.headers(),
            json=self.product_payload,
        )
        self.assertEqual(r.status_code, 201, r.text)
        self.product = r.json()
        self.body = {
            "supply_days": 30,
            "program": "balanced_meals",
            "screening_completed": True,
            "selections": [{"product_id": self.product["id"], "daily_servings": "1"}],
        }

    def tearDown(self):
        self.env.stop()
        support.StabilizationTests.tearDown(self)

    def post(self, path, body=None, role="member"):
        return self.client.post(
            self.root + path,
            headers=self.headers(role),
            **({} if body is None else {"json": body})
        )

    def generate(self, **changes):
        r = self.post("/lists", self.body | changes)
        self.assertEqual(r.status_code, 201, r.text)
        return r.json()

    def approve(self, row):
        return self.post(
            "/lists/" + row["id"] + "/approve",
            {
                "reviewed": True,
                "disclosure_acknowledged": True,
                "screening_still_current": True,
            },
        )

    def test_direct_store_click_is_not_a_sale(self):
        r = self.post("/storefront-click")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertFalse(r.json()["purchase_confirmed"])
        self.assertEqual(
            self.db.query(Activity).filter_by(kind="store_referral_click").count(), 1
        )
        self.assertEqual(self.post("/storefront-click", role="admin").status_code, 403)

    def test_quantities_all_supply_options_and_integer_prices(self):
        for days, qty in [(7, 1), (30, 3), (60, 6), (90, 9)]:
            row = self.generate(supply_days=days)
            i = row["snapshot"]["items"][0]
            self.assertEqual(i["quantity"], qty)
            self.assertEqual(i["line_total_cents"], qty * 1000)
            self.assertFalse(row["snapshot"]["external_cart_synced"])
        row = self.generate(
            supply_days=7,
            selections=[{"product_id": self.product["id"], "daily_servings": "1.5"}],
        )
        self.assertEqual(row["snapshot"]["items"][0]["quantity"], 2)

    def test_automatic_recommendations_respect_program_flavor_and_budget(self):
        row = self.generate(selections=[])
        self.assertEqual(row["snapshot"]["items"][0]["quantity"], 3)
        self.assertEqual(
            row["snapshot"]["generation_source"], "verified_catalog_recommendations"
        )
        self.assertFalse(
            self.generate(selections=[], program="general_wellness")["snapshot"][
                "items"
            ]
        )
        self.assertFalse(
            self.generate(selections=[], preferred_flavors=["chocolate"])["snapshot"][
                "items"
            ]
        )
        self.assertFalse(
            self.generate(selections=[], budget_cents=100)["snapshot"]["items"]
        )

    def test_minors_and_unknown_birthdate_never_call_ai(self):
        for birth in [datetime.utcnow() - timedelta(days=365 * 10), None]:
            self.member.date_of_birth = birth
            self.db.commit()
            with patch("app.nexgen.routes.recommend") as ai:
                row = self.generate(use_ai=True)
                ai.assert_not_called()
                self.assertEqual(row["snapshot"]["items"], [])
            self.assertEqual(
                self.client.get(
                    self.root + "/catalog", headers=self.headers("member")
                ).json()["products"],
                [],
            )

    def test_risk_screening_and_supplement_free_alternatives(self):
        for field in [
            "medical_condition",
            "takes_medication",
            "pregnant_or_nursing",
            "professional_review_required",
            "supplement_free",
        ]:
            with patch("app.nexgen.routes.recommend") as ai:
                row = self.generate(**{field: True, "use_ai": True})
                ai.assert_not_called()
            self.assertEqual(row["snapshot"]["items"], [])
            self.assertTrue(row["snapshot"]["alternatives"])
        self.assertEqual(
            self.post("/lists", self.body | {"screening_completed": False}).status_code,
            422,
        )

    def test_allergen_aliases_diet_and_ingredient_exclusion(self):
        p = self.db.get(Product, self.product["id"])
        p.ingredients = "Whey protein with almond and wheat"
        p.allergens = '["milk", "almond", "wheat"]'
        self.db.commit()
        for tags in [["dairy"], ["tree nuts"], ["gluten"]]:
            self.assertFalse(self.generate(allergens=tags)["snapshot"]["items"])
        self.assertFalse(self.generate(avoid_ingredients=["whey"])["snapshot"]["items"])
        self.assertFalse(
            self.generate(dietary_requirements=["vegan"])["snapshot"]["items"]
        )

    def test_budget_substitution_and_flavor_preservation(self):
        other = self.post(
            "/admin/catalog",
            self.product_payload
            | {"sku": "FIXTURE-CHEAP", "flavor": "Chocolate", "price_cents": 500},
            "admin",
        ).json()
        self.assertFalse(self.generate(budget_cents=2000)["snapshot"]["items"])
        row = self.generate(budget_cents=2000, allow_substitutions=True)
        item = row["snapshot"]["items"][0]
        self.assertEqual(item["product_id"], other["id"])
        self.assertTrue(item["substituted"])
        self.assertEqual(row["snapshot"]["verified_product_subtotal_cents"], 1500)
        self.assertEqual(self.generate()["snapshot"]["items"][0]["flavor"], "Vanilla")
        self.assertFalse(
            self.generate(
                selections=[{"product_id": self.product["id"], "daily_servings": "3"}]
            )["snapshot"]["items"]
        )

    def test_unknown_price_does_not_become_zero_or_fit_budget(self):
        self.db.get(Product, self.product["id"]).price_cents = None
        self.db.commit()
        row = self.generate()
        self.assertIsNone(row["snapshot"]["items"][0]["line_total_cents"])
        self.assertFalse(row["snapshot"]["all_prices_verified"])
        self.assertEqual(self.generate(budget_cents=100000)["snapshot"]["items"], [])

    def test_approval_required_and_purchase_is_only_member_report(self):
        row = self.generate()
        path = "/lists/" + row["id"]
        self.assertEqual(self.post(path + "/storefront").status_code, 409)
        self.assertEqual(self.approve(row).status_code, 200)
        store = self.post(path + "/storefront").json()
        self.assertEqual(store["url"], "https://nexgen.herbalife.com/en-us/u")
        self.assertFalse(store["cart_transferred"])
        self.assertFalse(
            self.post(path + "/member-reported-purchase").json()["verified"]
        )
        self.post(path + "/member-reported-purchase")
        overview = self.client.get(
            self.root + "/admin/overview", headers=self.headers()
        ).json()
        self.assertEqual(overview["referral_clicks"], 1)
        self.assertEqual(overview["member_reported_purchases"], 1)
        self.assertIsNone(overview["verified_purchases"])
        self.assertIsNone(overview["verified_retail_revenue_cents"])

    def test_stale_catalog_requires_regeneration_and_reorder_uses_new_price(self):
        row = self.generate()
        self.db.get(Product, self.product["id"]).verified_at = (
            datetime.utcnow() - timedelta(days=31)
        )
        self.db.commit()
        self.assertEqual(self.approve(row).status_code, 409)
        r = self.client.put(
            self.root + "/admin/catalog/" + self.product["id"],
            headers=self.headers(),
            json=self.product_payload | {"price_cents": 1500},
        )
        self.assertEqual(r.status_code, 200, r.text)
        new = self.post("/lists/" + row["id"] + "/reorder", self.body).json()
        self.assertEqual(new["snapshot"]["items"][0]["line_total_cents"], 4500)
        self.assertEqual(new["status"], "review_required")
        self.assertIsNone(new["approved_at"])
        self.assertEqual(self.approve(row).status_code, 409)

    def test_member_isolation_and_admin_separation(self):
        row = self.generate()
        second = User(
            name="Other",
            email="other-member@example.com",
            role="member",
            active=True,
            password_hash="fixture",
        )
        self.db.add(second)
        self.db.flush()
        m = Member(first_name="Other", last_name="Member")
        self.db.add(m)
        self.db.flush()
        self.db.add(MemberAccount(user_id=second.id, member_id=m.id))
        self.db.commit()
        headers = {"Authorization": "Bearer " + create_token({"sub": str(second.id)})}
        self.assertEqual(
            self.client.post(
                self.root + "/lists/" + row["id"] + "/storefront", headers=headers
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(self.root + "/lists", headers=headers).json(), []
        )
        self.assertEqual(
            self.client.get(
                self.root + "/admin/overview", headers=self.headers("member")
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(self.root + "/lists", headers=self.headers()).status_code,
            403,
        )
        self.assertEqual(
            self.post("/admin/catalog", self.product_payload, "staff").status_code, 403
        )

    def test_official_link_and_price_validation(self):
        for url in [
            "https://evil.example/product",
            "https://nexgen.herbalife.com.evil.example/u",
            "https://user:secret@nexgen.herbalife.com/u",
            "javascript:alert(1)",
            "https://nexgen.herbalife.com/en-us/u?access_token=secret",
        ]:
            self.assertEqual(
                self.post(
                    "/admin/catalog",
                    self.product_payload | {"source_url": url},
                    "admin",
                ).status_code,
                422,
            )
        self.assertEqual(
            self.post(
                "/admin/catalog", self.product_payload | {"price_cents": -1}, "admin"
            ).status_code,
            422,
        )
        self.assertEqual(
            self.post(
                "/admin/catalog",
                self.product_payload | {"plan_daily_servings": "3"},
                "admin",
            ).status_code,
            400,
        )
        self.assertEqual(
            self.post("/lists", self.body | {"supply_days": 14}).status_code, 422
        )
        self.assertEqual(
            self.post(
                "/lists", self.body | {"herbalife_password": "never"}, "member"
            ).status_code,
            422,
        )

    def test_reminders_opt_in_only_and_no_message_sent(self):
        row = self.generate()
        self.approve(row)
        r = self.client.put(
            self.root + "/lists/" + row["id"] + "/reminder",
            headers=self.headers("member"),
            json={"opt_in": True},
        )
        self.assertTrue(r.json()["reminder_opt_in"])
        self.assertIsNotNone(r.json()["reminder_at"])
        r = self.client.put(
            self.root + "/lists/" + row["id"] + "/reminder",
            headers=self.headers("member"),
            json={"opt_in": False},
        )
        self.assertIsNone(r.json()["reminder_at"])

    def test_ai_selection_uses_only_catalog_and_verified_plan_quantities(self):
        with patch.dict(
            os.environ, {"NEXGEN_AI_ENABLED": "1", "OPENAI_API_KEY": "fixture"}
        ), patch(
            "app.nexgen.routes.recommend",
            return_value=([self.product["id"]], "ai_catalog_selection"),
        ) as ai:
            row = self.generate(use_ai=True, selections=[])
            self.assertEqual(row["snapshot"]["items"][0]["quantity"], 3)
            self.assertEqual(ai.call_args.args[1], "balanced_meals")
            self.assertEqual(ai.call_args.args[2], [])
        self.assertEqual(self.db.query(AIUsage).one().count, 1)

    def test_no_duplicate_product_family_stacking(self):
        other = self.post(
            "/admin/catalog",
            self.product_payload | {"sku": "FIXTURE-FLAVOR", "flavor": "Chocolate"},
            "admin",
        ).json()
        row = self.generate(
            selections=[
                {"product_id": self.product["id"], "daily_servings": "2"},
                {"product_id": other["id"], "daily_servings": "2"},
            ]
        )
        self.assertEqual(len(row["snapshot"]["items"]), 1)
        self.assertIn("stacking", row["snapshot"]["excluded"][0]["reason"])

    def test_feature_off(self):
        with patch.dict(os.environ, {"NEXGEN_SHOPPING_ENABLED": "0"}):
            self.assertEqual(
                self.client.get(
                    self.root + "/lists", headers=self.headers("member")
                ).status_code,
                404,
            )


if __name__ == "__main__":
    unittest.main()
