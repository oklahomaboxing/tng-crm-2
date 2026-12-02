"""Isolated local database; all external generation mocked or explicitly disabled."""

import os
import json
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch, Mock
from concurrent.futures import ThreadPoolExecutor
import test_stabilization as support
from app.social_growth.models import (
    Membership,
    Brand,
    Content,
    ContentVersion,
    Approval,
    PublishingPlan,
    Usage,
    Audit,
)
from app.social_growth.integrations import catalog, UnavailableAdapter
from app.models import User

from app.social_growth.routes import router as growth_router

if not any(
    getattr(r, "path", None) == "/api/growth/organizations" for r in support.app.routes
):
    support.app.include_router(growth_router)


class GrowthTests(unittest.TestCase):
    headers = support.StabilizationTests.headers

    def setUp(self):
        support.StabilizationTests.setUp(self)
        self.env = patch.dict(os.environ, {"GROWTH_ENABLED": "1", "OPENAI_API_KEY": ""})
        self.env.start()
        self.root = "/api/growth"
        r = self.client.post(
            self.root + "/organizations",
            headers=self.headers(),
            json={"name": "Test organization", "seed_tng_brands": True},
        )
        self.assertEqual(r.status_code, 201, r.text)
        self.org = r.json()["id"]
        self.base = self.root + "/organizations/" + self.org
        self.brands = self.get("/brands").json()
        self.brand = self.brands[0]["id"]

    def tearDown(self):
        self.env.stop()
        support.StabilizationTests.tearDown(self)

    def get(self, path, role="admin"):
        return self.client.get(self.base + path, headers=self.headers(role))

    def post(self, path, data, role="admin"):
        return self.client.post(self.base + path, headers=self.headers(role), json=data)

    def grant(self, role="editor"):
        self.db.add(
            Membership(org_id=self.org, user_id=self.users["staff"].id, role=role)
        )
        self.db.commit()

    def content(self, **extra):
        payload = {
            "brand_id": self.brand,
            "title": "Public training update",
            "body": "Training is available; contact the gym for confirmed schedules.",
            "platform": "instagram",
        } | extra
        r = self.post("/content", payload)
        self.assertEqual(r.status_code, 201, r.text)
        return r.json()

    def approve(self, row):
        r = self.post("/content/" + row["id"] + "/submit", {"version": row["version"]})
        self.assertEqual(r.status_code, 200, r.text)
        r = self.post(
            "/content/" + row["id"] + "/review",
            {"version": r.json()["version"], "decision": "approve"},
        )
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_auth_membership_and_existing_role_boundaries(self):
        self.assertEqual(self.client.get(self.root + "/organizations").status_code, 401)
        self.assertEqual(self.get("/brands", "staff").status_code, 404)
        self.assertEqual(self.get("/brands", "member").status_code, 403)
        self.assertEqual(len(self.brands), 6)
        self.grant("viewer")
        self.assertEqual(self.get("/brands", "staff").status_code, 200)
        self.assertEqual(
            self.post(
                "/content",
                {"brand_id": self.brand, "title": "x", "body": "x", "platform": "x"},
                "staff",
            ).status_code,
            403,
        )
        self.assertEqual(
            self.post(
                "/content",
                {
                    "brand_id": self.brand,
                    "title": "x",
                    "body": "x",
                    "platform": "instagram",
                },
                "staff",
            ).status_code,
            403,
        )

    def test_cross_tenant_ids_do_not_grant_access_even_to_admin(self):
        other = self.client.post(
            self.root + "/organizations", headers=self.headers(), json={"name": "Other"}
        ).json()["id"]
        brand = self.client.post(
            f"{self.root}/organizations/{other}/brands",
            headers=self.headers(),
            json={"name": "Other Brand"},
        ).json()["id"]
        self.assertEqual(
            self.post(
                "/content",
                {"brand_id": brand, "title": "x", "body": "x", "platform": "instagram"},
            ).status_code,
            404,
        )
        self.assertEqual(self.get("/content?brand_id=" + brand).status_code, 404)
        row = self.content()
        self.assertEqual(
            self.client.get(
                f'{self.root}/organizations/{other}/content/{row["id"]}/history',
                headers=self.headers(),
            ).status_code,
            404,
        )
        self.grant("editor")
        self.assertEqual(
            self.client.get(
                f"{self.root}/organizations/{other}/brands",
                headers=self.headers("staff"),
            ).status_code,
            404,
        )
        self.assertEqual(self.get("/content", "staff").json()[0]["id"], row["id"])

    def test_owner_only_membership_and_revocation(self):
        self.grant("editor")
        payload = {"user_id": self.users["rep"].id, "role": "reviewer"}
        self.assertEqual(
            self.client.put(
                self.base + "/members", headers=self.headers("staff"), json=payload
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.put(
                self.base + "/members", headers=self.headers(), json=payload
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.delete(
                self.base + f'/members/{self.users["admin"].id}', headers=self.headers()
            ).status_code,
            409,
        )
        self.assertEqual(
            self.client.delete(
                self.base + f'/members/{self.users["staff"].id}', headers=self.headers()
            ).status_code,
            200,
        )
        self.assertEqual(self.get("/content", "staff").status_code, 404)

    def test_approval_schedule_and_edit_invalidation(self):
        row = self.content()
        now = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        self.assertEqual(
            self.post(
                "/content/" + row["id"] + "/schedule",
                {"version": row["version"], "scheduled_at": now},
            ).status_code,
            409,
        )
        row = self.approve(row)
        r = self.post(
            "/content/" + row["id"] + "/schedule",
            {"version": row["version"], "scheduled_at": now},
        )
        self.assertEqual(r.status_code, 201, r.text)
        self.assertEqual(r.json()["version"], row["version"])
        current = self.get("/content").json()[0]
        self.assertEqual(
            self.post(
                "/content/" + row["id"] + "/schedule",
                {"version": row["version"], "scheduled_at": now},
            ).status_code,
            409,
        )
        payload = {
            k: current[k]
            for k in [
                "brand_id",
                "title",
                "body",
                "platform",
                "audience",
                "objective",
                "keyword",
                "cta",
            ]
        }
        payload["version"] = current["version"]
        payload["body"] = "Edited content requires another approval"
        changed = self.client.put(
            self.base + "/content/" + row["id"], headers=self.headers(), json=payload
        )
        self.assertEqual(changed.status_code, 200, changed.text)
        self.assertEqual(changed.json()["status"], "draft")
        plans = self.get("/calendar").json()
        self.assertEqual(plans[0]["status"], "cancelled")
        self.assertTrue(plans[0]["manual_only"])
        self.assertGreaterEqual(
            len(self.get("/content/" + row["id"] + "/history").json()["versions"]), 5
        )
        self.assertEqual(
            self.client.put(
                self.base + "/content/" + row["id"],
                headers=self.headers(),
                json=payload,
            ).status_code,
            409,
        )

    def test_editor_cannot_approve_reviewer_cannot_edit(self):
        self.grant("editor")
        row = self.content()
        row = self.post(
            "/content/" + row["id"] + "/submit", {"version": row["version"]}
        ).json()
        self.assertEqual(
            self.post(
                "/content/" + row["id"] + "/review",
                {"version": row["version"], "decision": "approve"},
                "staff",
            ).status_code,
            403,
        )
        self.db.get(Membership, (self.org, self.users["staff"].id)).role = "reviewer"
        self.db.commit()
        self.assertEqual(
            self.post(
                "/content/" + row["id"] + "/review",
                {"version": row["version"], "decision": "approve"},
                "staff",
            ).status_code,
            200,
        )
        self.assertEqual(
            self.post(
                "/content",
                {
                    "brand_id": self.brand,
                    "title": "x",
                    "body": "x",
                    "platform": "instagram",
                },
                "staff",
            ).status_code,
            403,
        )

    def test_schedule_requires_timezone_future_and_current_approval(self):
        row = self.approve(self.content())
        path = "/content/" + row["id"] + "/schedule"
        self.assertEqual(
            self.post(
                path, {"version": row["version"], "scheduled_at": "2030-01-01T10:00:00"}
            ).status_code,
            422,
        )
        self.assertEqual(
            self.post(
                path,
                {"version": row["version"], "scheduled_at": "2020-01-01T10:00:00Z"},
            ).status_code,
            400,
        )
        self.assertEqual(
            self.post(
                path,
                {"version": row["version"], "scheduled_at": "2040-01-01T10:00:00Z"},
            ).status_code,
            400,
        )
        self.assertEqual(
            self.post(
                path,
                {
                    "version": row["version"] - 1,
                    "scheduled_at": (
                        datetime.now(timezone.utc) + timedelta(days=1)
                    ).isoformat(),
                },
            ).status_code,
            409,
        )

    def test_template_is_labeled_and_saved_without_provider(self):
        payload = {
            "brand_id": self.brand,
            "brief": "Public beginner boxing tutorial for adults",
            "platform": "instagram",
            "public_facts_confirmed": True,
        }
        with patch("openai.OpenAI") as provider:
            r = self.post("/generate", payload)
            self.assertEqual(r.status_code, 200, r.text)
            provider.assert_not_called()
        self.assertEqual(r.json()["source"], "template")
        self.assertTrue(r.json()["saved"])
        self.assertEqual(r.json()["content"]["status"], "draft")
        self.assertEqual(self.db.query(Usage).count(), 0)
        self.assertEqual(
            self.post(
                "/generate", payload | {"public_facts_confirmed": False}
            ).status_code,
            422,
        )

    def test_generation_provider_failure_limits_and_no_secret_leak(self):
        payload = {
            "brand_id": self.brand,
            "brief": "Approved public facts about boxing training",
            "platform": "instagram",
            "public_facts_confirmed": True,
            "use_ai": True,
        }
        self.client.put(
            self.base + "/settings",
            headers=self.headers(),
            json={"mode": "assisted", "paused": True, "ai_limit": 1},
        )
        with patch.dict(
            os.environ, {"OPENAI_API_KEY": "fixture-only-never-expose"}
        ), patch("openai.OpenAI", side_effect=RuntimeError("secret provider details")):
            r = self.post("/generate", payload)
            self.assertEqual(r.status_code, 200, r.text)
            self.assertEqual(r.json()["source"], "template")
            self.assertNotIn("secret provider details", r.text)
            self.assertNotIn("fixture-only", r.text)
            self.assertEqual(self.post("/generate", payload).status_code, 429)
        self.assertEqual(self.get("/overview").json()["ai_attempts_used"], 1)

    def test_valid_ai_response_and_invalid_output_fallback(self):
        payload = {
            "brand_id": self.brand,
            "brief": "Public facts only about boxing training",
            "platform": "youtube",
            "public_facts_confirmed": True,
            "use_ai": True,
        }
        client = Mock()
        response = Mock()
        response.choices = [
            Mock(
                message=Mock(
                    content=json.dumps(
                        {
                            "title": "Approved facts",
                            "body": "Boxing training, contact us for details.",
                        }
                    )
                )
            )
        ]
        client.chat.completions.create.return_value = response
        with patch.dict(os.environ, {"OPENAI_API_KEY": "fixture"}), patch(
            "openai.OpenAI", return_value=client
        ):
            r = self.post("/generate", payload)
            self.assertEqual(r.json()["content"]["source"], "ai")
            self.assertEqual(r.json()["content"]["status"], "draft")
            response.choices[0].message.content = '{"title":[],"body":"bad"}'
            self.assertEqual(
                self.post("/generate", payload).json()["source"], "template"
            )

    def test_keywords_never_fabricate_metrics_and_duplicates_conflict(self):
        r = self.post(
            "/keywords", {"brand_id": self.brand, "phrase": "boxing Oklahoma City"}
        )
        self.assertEqual(r.status_code, 201, r.text)
        self.assertEqual(
            self.post(
                "/keywords", {"brand_id": self.brand, "phrase": "boxing Oklahoma City"}
            ).status_code,
            409,
        )
        row = self.get("/keywords").json()[0]
        self.assertFalse(row["verified"])
        self.assertIsNone(row["monthly_volume"])
        self.assertIsNone(row["ranking"])
        self.assertEqual(
            self.post(
                "/keywords",
                {"brand_id": self.brand, "phrase": "x", "monthly_volume": 1000},
            ).status_code,
            422,
        )

    def test_dashboard_uses_real_workflow_counts_and_null_provider_metrics(self):
        self.content()
        r = self.get("/overview").json()
        self.assertEqual(r["workflow_counts"]["draft"], 1)
        self.assertTrue(all(v is None for v in r["metrics"].values()))
        self.assertIsNone(r["last_synced_at"])
        self.assertEqual(r["draft_activity"][0]["count"], 1)
        self.assertEqual(
            self.get("/overview?start=2026-01-01T00:00:00").status_code, 400
        )
        self.assertEqual(
            self.get(
                "/overview?start=2030-01-01T00:00:00Z&end=2020-01-01T00:00:00Z"
            ).status_code,
            400,
        )

    def test_disabled_connections_no_autonomous_billing_or_publish(self):
        rows = self.get("/integrations").json()
        self.assertFalse(rows["publishing_enabled"])
        self.assertFalse(rows["billing_enabled"])
        self.assertEqual(len(catalog()), 15)
        self.assertTrue(
            all(not p["connected"] and not p["publishing"] for p in rows["providers"])
        )
        with self.assertRaises(NotImplementedError):
            UnavailableAdapter("instagram").publish("anything")
        self.assertEqual(
            self.client.put(
                self.base + "/settings",
                headers=self.headers(),
                json={"mode": "autonomous", "paused": False, "ai_limit": 20},
            ).status_code,
            422,
        )

    def test_pause_archive_brand_edit_and_audit(self):
        row = self.content()
        self.assertEqual(
            self.post(
                "/content/" + row["id"] + "/archive", {"version": row["version"]}
            ).status_code,
            200,
        )
        self.assertEqual(self.get("/content").json()[0]["status"], "archived")
        self.assertEqual(
            self.client.put(
                self.base + "/settings",
                headers=self.headers(),
                json={"mode": "manual", "paused": True, "ai_limit": 0},
            ).status_code,
            200,
        )
        actions = [r["action"] for r in self.get("/audit").json()]
        self.assertIn("content.archived", actions)
        self.assertIn("settings.updated", actions)
        brand = self.brands[0]
        fields = {
            k: brand[k]
            for k in ["name", "voice", "audience", "market", "website", "color"]
        }
        fields["website"] = "javascript:alert(1)"
        self.assertEqual(
            self.client.put(
                self.base + "/brands/" + self.brand, headers=self.headers(), json=fields
            ).status_code,
            422,
        )
        self.assertEqual(self.post("/brands", {"name": brand["name"]}).status_code, 409)

    def test_feature_flag_off(self):
        with patch.dict(os.environ, {"GROWTH_ENABLED": "0"}):
            self.assertEqual(self.get("/brands").status_code, 404)

    def test_database_write_rate_limit(self):
        from app.social_growth.models import RequestBudget

        bucket = datetime.utcnow().strftime("%Y%m%d%H%M")
        row = self.db.get(RequestBudget, ("growth", self.users["admin"].id, bucket))
        row.count = 30
        self.db.commit()
        self.assertEqual(
            self.post(
                "/campaigns",
                {
                    "brand_id": self.brand,
                    "name": "Limited",
                    "objective": "A measured objective",
                },
            ).status_code,
            429,
        )

    def test_concurrent_stale_submission_only_one_succeeds(self):
        row = self.content()
        headers = self.headers()
        path = self.base + "/content/" + row["id"] + "/submit"
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(
                executor.map(
                    lambda _: self.client.post(
                        path, headers=headers, json={"version": row["version"]}
                    ).status_code,
                    range(2),
                )
            )
        self.assertEqual(sorted(results), [200, 409])


if __name__ == "__main__":
    unittest.main()
