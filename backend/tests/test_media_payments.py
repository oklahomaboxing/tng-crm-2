"""Paid media pass tests: no live charges, notifications or production database."""

import unittest
from unittest.mock import Mock, patch
import requests
from test_event_media import EventMediaTests
from app.events.media import MediaApplication
from app.events.media_payments import MediaPayment
from app.ticketing.models import IssuedTicket, TicketOrder, TicketDelivery
from app.ticketing.security import decrypt_token
from app.ticketing.service import scan_ticket
import test_stabilization as support


class PaidMediaTests(unittest.TestCase):
    setUp = support.StabilizationTests.setUp
    tearDown = support.StabilizationTests.tearDown
    headers = support.StabilizationTests.headers
    payment = support.StabilizationTests.payment
    event = EventMediaTests.event
    body = EventMediaTests.body
    key = "a" * 32

    def checkout(self, people=1):
        self.event()
        with patch.dict("os.environ", {"CLOVER_API_TOKEN": "fake-test-token"}), patch(
            "app.events.media_payments.requests.post",
            return_value=Mock(
                status_code=200,
                json=lambda: {
                    "checkoutSessionId": "media-checkout",
                    "href": "https://checkout.clover.com/test",
                },
            ),
        ) as post:
            result = self.client.post(
                self.base + "/apply",
                json=self.body(checkout_key=self.key, team_size=people),
            )
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(
            result.json()["checkout_url"], "https://checkout.clover.com/test"
        )
        self.assertEqual(
            post.call_args.kwargs["json"]["shoppingCart"]["lineItems"][0]["price"], 6000
        )
        self.assertEqual(
            post.call_args.kwargs["json"]["shoppingCart"]["lineItems"][0]["unitQty"],
            people,
        )
        self.assertEqual(self.db.query(IssuedTicket).count(), 0)

    def paid(self, amount=6000, **extra):
        evidence = {"id": "payment-1", "amount": amount, "result": "SUCCESS", **extra}
        with patch.dict("os.environ", {"CLOVER_API_TOKEN": "fake-test-token"}), patch(
            "app.events.media_payments.requests.get",
            return_value=Mock(json=lambda: evidence),
        ), patch("app.ticketing.delivery.deliver_order", return_value=[]) as delivery:
            result = self.payment("media-checkout")
        return result, delivery

    def test_checkout_verified_payment_email_qr_and_single_use_checkin(self):
        self.checkout(2)
        result, delivery = self.paid(12000)
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(self.db.query(MediaApplication).one().status, "approved")
        self.assertEqual(self.db.query(IssuedTicket).count(), 2)
        self.assertEqual(self.db.query(TicketDelivery).one().channel, "email")
        delivery.assert_called_once()
        again, _ = self.paid(12000)
        self.assertEqual(again.status_code, 200, again.text)
        self.assertEqual(self.db.query(TicketOrder).count(), 1)
        self.assertEqual(self.db.query(IssuedTicket).count(), 2)
        ticket = self.db.query(IssuedTicket).first()
        raw = decrypt_token(ticket.qr_token_encrypted)
        scanned = scan_ticket(self.db, self.e.id, raw, self.users["staff"].id)
        self.assertEqual(scanned["ticket_type_name"], "Media Pass")
        self.assertEqual(scanned["result"], "admitted")
        self.assertEqual(
            scan_ticket(self.db, self.e.id, raw, self.users["staff"].id)["result"],
            "already_used",
        )
        status = self.client.post(
            self.base + "/payment-status", json={"checkout_key": self.key}
        ).json()
        self.assertTrue(status["ticket_url"])

    def test_return_or_unsigned_callback_cannot_approve(self):
        self.checkout()
        status = self.client.post(
            self.base + "/payment-status", json={"checkout_key": self.key}
        ).json()
        self.assertEqual(status["application_status"], "pending")
        self.assertIsNone(status["ticket_url"])
        self.assertEqual(
            self.client.post(
                "/api/clover/webhook",
                json={
                    "Type": "PAYMENT",
                    "Status": "APPROVED",
                    "Data": "media-checkout",
                    "Id": "payment-1",
                },
            ).status_code,
            401,
        )
        self.assertEqual(
            self.client.post(
                self.base + "/payment-status", json={"checkout_key": "x" * 32}
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.put(
                self.base + "/requests/1",
                headers=self.headers(),
                json={"status": "approved"},
            ).status_code,
            409,
        )

    def test_underpayment_failed_refunded_or_currency_mismatch_never_issues(self):
        self.checkout()
        for amount, other in [
            (5999, {}),
            (6000, {"result": "FAIL"}),
            (6000, {"currency": "EUR"}),
            (6000, {"refunds": {"elements": [{"id": "refund"}]}}),
        ]:
            result, _ = self.paid(amount, **other)
            self.assertEqual(result.status_code, 409, result.text)
        self.assertEqual(self.db.query(IssuedTicket).count(), 0)
        self.assertEqual(self.db.query(MediaApplication).one().status, "pending")

    def test_same_browser_retry_reuses_checkout_other_browser_gets_no_link(self):
        self.checkout()
        with patch("app.events.media_payments.requests.post") as post:
            same = self.client.post(
                self.base + "/apply", json=self.body(checkout_key=self.key)
            )
            other = self.client.post(
                self.base + "/apply", json=self.body(checkout_key="b" * 32)
            )
        self.assertIn("checkout_url", same.json())
        self.assertEqual(other.json(), {"received": True})
        post.assert_not_called()

    def test_timeout_is_not_retried_and_request_can_resume(self):
        self.event()
        with patch.dict("os.environ", {"CLOVER_API_TOKEN": "fake-test-token"}), patch(
            "app.events.media_payments.requests.post", side_effect=requests.Timeout
        ) as post:
            for _ in range(2):
                result = self.client.post(
                    self.base + "/apply", json=self.body(checkout_key=self.key)
                )
                self.assertIn(result.status_code, (503, 409))
            self.assertEqual(post.call_count, 1)
        self.assertEqual(self.db.query(MediaPayment).one().state, "unknown")

    def test_staff_decline_and_refund_suspend_access(self):
        self.checkout()
        result, _ = self.paid()
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(
            self.client.put(
                self.base + "/requests/1",
                headers=self.headers(),
                json={"status": "declined"},
            ).status_code,
            200,
        )
        self.assertEqual(self.db.query(IssuedTicket).one().status, "void")
        result, _ = self.paid()
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(self.db.query(MediaApplication).one().status, "declined")
        refund = self.payment("media-checkout", Status="REFUNDED")
        self.assertEqual(refund.status_code, 200, refund.text)
        result, _ = self.paid()
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(self.db.query(IssuedTicket).one().status, "void")
        self.assertEqual(self.db.query(TicketOrder).one().payment_status, "refunded")
