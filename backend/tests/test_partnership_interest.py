"""Draft/review/public inquiry boundaries; no messages, charges or live data."""

import unittest
from datetime import date, timedelta
import test_stabilization as support
from app.events.partnership_interest import PartnershipCampaign, PartnershipLead
from app.matchmaker.models import BoxingEvent
from app.revenue.models import RevenueOrganization, EventRevenueProspect
from app.ticketing.models import TicketOrder


class PartnershipInterestTests(unittest.TestCase):
    setUp = support.StabilizationTests.setUp
    tearDown = support.StabilizationTests.tearDown
    headers = support.StabilizationTests.headers

    def event(self):
        row = BoxingEvent(
            slug="partnership-test",
            name="Test Fight Night",
            event_date="2030-05-01",
            venue="Test Arena",
        )
        self.db.add(row)
        self.db.commit()
        self.e = row
        self.base = f"/api/events/{row.id}/partners"
        return row

    def save(self, **changes):
        data = self.client.get(self.base + "/draft", headers=self.headers()).json()
        body = {
            k: data[k]
            for k in (
                "version",
                "title",
                "intro",
                "vendor_price_cents",
                "vendor_details",
            )
        }
        return self.client.put(
            self.base + "/draft",
            headers=self.headers(),
            json={**body, "previous_partner_ids": [], **changes},
        )

    def publish(self):
        result = self.save()
        self.assertEqual(result.status_code, 200, result.text)
        self.version = result.json()["version"]
        result = self.client.post(
            self.base + "/publication",
            headers=self.headers(),
            json={"version": self.version, "approved": True},
        )
        self.assertEqual(result.status_code, 200, result.text)

    def body(self, **changes):
        return {
            "request_key": "a" * 32,
            "campaign_version": self.version,
            "name": "Test Person",
            "business_name": "Test Local Business",
            "email": "business@example.com",
            "phone": "4055550101",
            "kind": "sponsor",
            "package_id": "contender",
            "details": "Interested in local boxing",
            "consent": True,
            **changes,
        }

    def test_no_public_draft_or_inquiries_before_approval(self):
        self.event()
        self.assertEqual(self.client.get(self.base + "/public").status_code, 404)
        self.assertFalse(
            self.client.get(self.base + "/draft", headers=self.headers()).json()[
                "saved"
            ]
        )
        self.assertEqual(self.client.get(self.base + "/draft").status_code, 401)
        for role in ("member", "fighter", "rep"):
            self.assertEqual(
                self.client.get(
                    self.base + "/draft", headers=self.headers(role)
                ).status_code,
                403,
            )
            self.assertEqual(
                self.client.get(
                    self.base + "/leads", headers=self.headers(role)
                ).status_code,
                403,
            )
        self.version = 1
        self.assertEqual(
            self.client.post(self.base + "/inquire", json=self.body()).status_code, 409
        )
        self.assertEqual(self.db.query(PartnershipLead).count(), 0)
        self.assertEqual(self.save().status_code, 200)
        self.assertFalse(self.db.query(PartnershipCampaign).one().published)
        self.assertTrue(
            self.client.get(self.base + "/draft", headers=self.headers()).json()[
                "saved"
            ]
        )
        self.assertEqual(self.client.get(self.base + "/public").status_code, 404)

    def test_only_admin_approves_exact_saved_version_and_edits_unpublish(self):
        self.event()
        data = self.save().json()
        self.assertEqual(
            self.client.post(
                self.base + "/publication",
                headers=self.headers("staff"),
                json={"version": data["version"], "approved": True},
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                self.base + "/publication",
                headers=self.headers(),
                json={"version": 1, "approved": True},
            ).status_code,
            409,
        )
        self.assertEqual(
            self.client.post(
                self.base + "/publication",
                headers=self.headers(),
                json={"version": data["version"], "approved": True},
            ).status_code,
            200,
        )
        public = self.client.get(self.base + "/public")
        self.assertEqual(public.status_code, 200)
        self.assertEqual(
            [t["price_cents"] for t in public.json()["tiers"]],
            [50000, 100000, 150000, 300000],
        )
        self.assertEqual(public.json()["vendor_price_cents"], 15000)
        self.assertEqual(
            self.save(intro="Revised event partner introduction.").status_code, 200
        )
        self.assertEqual(self.client.get(self.base + "/public").status_code, 404)
        self.assertEqual(self.save(version=1).status_code, 409)

    def test_public_inquiry_records_real_server_price_not_sale_and_retry_is_idempotent(
        self,
    ):
        self.event()
        self.publish()
        orders = self.db.query(TicketOrder).count()
        result = self.client.post(self.base + "/inquire", json=self.body(price_cents=1))
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(
            self.client.post(
                self.base + "/inquire", json=self.body(price_cents=1)
            ).status_code,
            200,
        )
        self.assertEqual(self.db.query(PartnershipLead).count(), 1)
        lead = self.db.query(PartnershipLead).one()
        self.assertEqual(lead.price_cents, 100000)
        self.assertEqual(lead.status, "new")
        self.assertEqual(self.db.query(TicketOrder).count(), orders)
        self.assertEqual(self.client.get(self.base + "/leads").status_code, 401)
        self.assertNotIn(
            "business@example.com", self.client.get(self.base + "/public").text
        )
        self.assertEqual(
            self.client.post(
                self.base + "/inquire", json=self.body(name="Different Person")
            ).status_code,
            409,
        )
        result = self.client.post(
            self.base + "/inquire",
            json=self.body(request_key="b" * 32, kind="vendor", package_id="vendor"),
        )
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(
            self.db.query(PartnershipLead).filter_by(kind="vendor").one().price_cents,
            15000,
        )

    def test_invalid_selection_consent_stale_version_and_honeypot(self):
        self.event()
        self.publish()
        for changes, status in [
            ({"kind": "vendor", "package_id": "community"}, 422),
            ({"consent": False}, 422),
            ({"campaign_version": 1}, 409),
            ({"phone": "invalid"}, 422),
        ]:
            self.assertEqual(
                self.client.post(
                    self.base + "/inquire", json=self.body(**changes)
                ).status_code,
                status,
            )
        self.assertEqual(
            self.client.post(
                self.base + "/inquire", json=self.body(website_confirmation="bot")
            ).status_code,
            200,
        )
        self.assertEqual(self.db.query(PartnershipLead).count(), 0)

    def test_only_selected_paid_past_sponsors_appear_without_private_contacts(self):
        self.event()
        past = BoxingEvent(
            slug="past",
            name="Past Event",
            event_date=(date.today() - timedelta(days=30)).isoformat(),
        )
        org = RevenueOrganization(
            business_name="Recorded Sponsor", email="private@example.com"
        )
        self.db.add_all([past, org])
        self.db.flush()
        paid = EventRevenueProspect(
            event_id=past.id,
            organization_id=org.id,
            prospect_type="SPONSOR",
            status="PAID",
        )
        prospect = EventRevenueProspect(
            event_id=past.id,
            organization_id=org.id,
            prospect_type="SPONSOR",
            status="NEW",
        )
        self.db.add_all([paid, prospect])
        self.db.commit()
        draft = self.client.get(self.base + "/draft", headers=self.headers()).json()
        self.assertEqual(len(draft["previous_partner_candidates"]), 1)
        self.assertEqual(draft["previous_partners"], [])
        self.assertEqual(self.save(previous_partner_ids=[prospect.id]).status_code, 422)
        data = self.save(previous_partner_ids=[paid.id]).json()
        self.assertEqual(
            self.client.post(
                self.base + "/publication",
                headers=self.headers(),
                json={"version": data["version"], "approved": True},
            ).status_code,
            200,
        )
        public = self.client.get(self.base + "/public")
        self.assertEqual(len(public.json()["previous_partners"]), 1)
        self.assertNotIn("private@example.com", public.text)
        self.assertNotIn("recommended_ask", public.text)

    def test_staff_lead_review_and_rate_limiting(self):
        self.event()
        self.publish()
        self.client.post(self.base + "/inquire", json=self.body())
        lead = self.db.query(PartnershipLead).one()
        self.assertEqual(
            self.client.put(
                self.base + f"/leads/{lead.id}",
                headers=self.headers("staff"),
                json={"status": "qualified", "notes": "Call about placement"},
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.put(
                self.base + f"/leads/{lead.id}",
                headers=self.headers("member"),
                json={"status": "qualified"},
            ).status_code,
            403,
        )
        for _ in range(9):
            self.assertEqual(
                self.client.post(
                    self.base + "/inquire", json=self.body(website_confirmation="bot")
                ).status_code,
                200,
            )
        self.assertEqual(
            self.client.post(self.base + "/inquire", json=self.body()).status_code, 429
        )
