import unittest
import test_contract_deductions as fixtures
from app.matchmaker.models import BoxingBout


class TicketTermsTests(unittest.TestCase):
    setUp = fixtures.ContractDeductionTests.setUp
    tearDown = fixtures.ContractDeductionTests.tearDown
    headers = fixtures.ContractDeductionTests.headers
    contract = fixtures.ContractDeductionTests.contract

    def test_generate_reload_save_and_remove(self):
        self.contract("draft")
        bout = self.db.get(BoxingBout, self.c.bout_id)
        bout.blue_purse = 800
        self.db.commit()
        path = f"/api/boxing/bouts/{bout.id}/contracts/red"
        data = dict(ticket_allocation=True, ticket_face_value="500",
                    fighter_terms="10 tickets at $50", ticket_commission_percent=12)
        response = self.client.post(path, headers=self.headers(), json=data)
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["gross_purse"], 1)
        self.assertIn("$500.00", body["additional_terms"])
        self.assertIn("100%", body["additional_terms"])
        self.assertEqual(body["ticket_commission_percent"], 12)
        self.db.expire_all()
        self.assertEqual((bout.red_purse, bout.blue_purse), (1, 800))
        workspace = f"/api/boxing/events/{bout.event_id}/workspace"
        result = self.client.get(workspace, headers=self.headers())
        self.assertEqual(result.status_code, 200, result.text)
        saved = result.json()["bouts"][0]["red_contract"]
        self.assertEqual(saved["ticket_face_value"], "500.00")
        self.assertEqual(saved["fighter_terms"], data["fighter_terms"])
        edit = f"/api/boxing/contracts/{self.c.id}/terms"
        for amount in ("", "-3", "0", "1.555", "NaN"):
            r = self.client.patch(edit, headers=self.headers(), json={"ticket_face_value": amount})
            self.assertEqual(r.status_code, 400, r.text)
        r = self.client.patch(edit, headers=self.headers(), json={"ticket_face_value": "700"})
        self.assertEqual(r.status_code, 200, r.text)
        self.db.expire_all()
        self.assertEqual(self.c.additional_terms.count("100%"), 1)
        self.assertIn("$700.00", self.c.additional_terms)
        pdf = self.client.get(edit.replace("/terms", "/official-pdf"), headers=self.headers())
        self.assertTrue(pdf.content.startswith(b"%PDF"))
        r = self.client.patch(edit, headers=self.headers(), json={"ticket_allocation": False})
        self.assertEqual(r.status_code, 200, r.text)
        self.db.expire_all()
        self.assertEqual(self.c.additional_terms, data["fighter_terms"])

    def test_signed_contract_locked(self):
        self.contract("signed")
        response = self.client.patch(f"/api/boxing/contracts/{self.c.id}/terms",
            headers=self.headers(), json=dict(ticket_allocation=True, ticket_face_value="500"))
        self.assertEqual(response.status_code, 409, response.text)
        self.db.expire_all()
        self.assertEqual(self.c.gross_purse, 1000)
