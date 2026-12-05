"""Company-wide publication approved by owner; no invented event or live requests."""

import unittest
from unittest.mock import patch
import test_stabilization as support
from app.events.general_partnerships import GeneralPartnershipLead


class GeneralPartnershipTests(unittest.TestCase):
    setUp = support.StabilizationTests.setUp
    tearDown = support.StabilizationTests.tearDown
    headers = support.StabilizationTests.headers

    def body(self, **changes):
        return {
            "request_key": "g" * 32,
            "campaign_version": 2,
            "name": "Test Contact",
            "business_name": "Test Business",
            "email": "test@example.com",
            "kind": "sponsor",
            "package_id": "platinum",
            "consent": True,
            **changes,
        }

    def test_approved_company_page_has_prices_without_claiming_event_details(self):
        r = self.client.get("/api/partnerships/public")
        self.assertEqual(r.status_code, 200, r.text)
        d = r.json()
        self.assertEqual(d["public_url"], "https://tngos.tngboxinggym.com/partners")
        self.assertIsNone(d["event_id"])
        self.assertEqual(d["event_date"], "Date to be confirmed")
        self.assertEqual(d["vendor_price_cents"], 15000)
        self.assertEqual(d["previous_partners"], [])
        self.assertEqual(
            [t["price_cents"] for t in d["tiers"]], [150000, 300000, 500000, 1000000]
        )
        self.assertEqual([t["included_seats"] for t in d["tiers"]], [2, 4, 8, 8])
        self.assertEqual(
            [t["billing_period"] for t in d["tiers"]],
            ["per_event", "per_event", "per_event", "annual"],
        )
        self.assertEqual(
            [t["corner_post"] for t in d["tiers"]], [False, False, True, True]
        )
        self.assertEqual(d["version"], 2)
        with patch.dict("os.environ", {"PARTNERSHIP_PUBLIC_ENABLED": "0"}):
            self.assertEqual(
                self.client.get("/api/partnerships/public").status_code, 404
            )
            self.assertEqual(
                self.client.post(
                    "/api/partnerships/inquire", json=self.body()
                ).status_code,
                404,
            )

    def test_general_leads_use_server_prices_idempotency_and_staff_review(self):
        for _ in range(2):
            r = self.client.post(
                "/api/partnerships/inquire", json=self.body(price_cents=1)
            )
            self.assertEqual(r.status_code, 200, r.text)
        row = self.db.query(GeneralPartnershipLead).one()
        self.assertEqual(row.price_cents, 1000000)
        self.assertIsNone(row.event_id)
        self.assertEqual(self.client.get("/api/partnerships/leads").status_code, 401)
        self.assertEqual(
            self.client.get(
                "/api/partnerships/leads", headers=self.headers("member")
            ).status_code,
            403,
        )
        self.assertEqual(
            len(
                self.client.get(
                    "/api/partnerships/leads", headers=self.headers()
                ).json()
            ),
            1,
        )
        self.assertEqual(
            self.client.put(
                f"/api/partnerships/leads/{row.id}",
                headers=self.headers("staff"),
                json={"status": "qualified", "notes": "Call back"},
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.post(
                "/api/partnerships/inquire", json=self.body(name="Other Contact")
            ).status_code,
            409,
        )
        r = self.client.post(
            "/api/partnerships/inquire",
            json=self.body(request_key="h" * 32, kind="vendor", package_id="vendor"),
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(
            self.db.query(GeneralPartnershipLead)
            .filter_by(kind="vendor")
            .one()
            .price_cents,
            15000,
        )

    def test_consent_validation_honeypot_and_version(self):
        for changes, code in [
            ({"consent": False}, 422),
            ({"kind": "vendor"}, 422),
            ({"campaign_version": 1}, 409),
        ]:
            self.assertEqual(
                self.client.post(
                    "/api/partnerships/inquire", json=self.body(**changes)
                ).status_code,
                code,
            )
        self.assertEqual(
            self.client.post(
                "/api/partnerships/inquire", json=self.body(website_confirmation="bot")
            ).status_code,
            200,
        )
        self.assertEqual(self.db.query(GeneralPartnershipLead).count(), 0)

    def test_historical_inquiries_keep_their_original_package_and_price(self):
        row = GeneralPartnershipLead(
            request_key="legacy-key-" + "x" * 32,
            payload_hash="0" * 64,
            name="Previous Contact",
            business_name="Previous Business",
            email="previous@example.com",
            kind="sponsor",
            package_id="championship",
            price_cents=300000,
            campaign_version=1,
        )
        self.db.add(row)
        self.db.commit()
        response = self.client.post("/api/partnerships/inquire", json=self.body())
        self.assertEqual(response.status_code, 200, response.text)
        self.db.refresh(row)
        self.assertEqual(
            (row.package_id, row.price_cents, row.campaign_version),
            ("championship", 300000, 1),
        )
        self.assertEqual(
            self.db.query(GeneralPartnershipLead)
            .filter_by(package_id="platinum")
            .one()
            .price_cents,
            1000000,
        )
