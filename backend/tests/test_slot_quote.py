import unittest
import test_contract_deductions as fixtures
from app.matchmaker.models import BoxingBout, BoxingFighter
from unittest.mock import patch
from reportlab.pdfgen.canvas import Canvas


class SlotTests(unittest.TestCase):
    setUp = fixtures.ContractDeductionTests.setUp
    tearDown = fixtures.ContractDeductionTests.tearDown
    headers = fixtures.ContractDeductionTests.headers
    contract = fixtures.ContractDeductionTests.contract

    def test_quote(self):
        self.contract()
        bout = self.db.get(BoxingBout, self.c.bout_id)
        path = f"/api/boxing/bouts/{bout.id}/slot-quote"
        red = dict(fighter_id=bout.red_fighter_id, purse=100000, hotel=12500, travel=20000,
                   per_diem=5000, medicals=8500, other=0)
        blue = dict(red, fighter_id=bout.blue_fighter_id, purse=80000, other=1250)
        form = dict(enabled=True, version=0, red=red, blue=blue, manager="Sample Manager")
        def put():
            return self.client.put(path, headers=self.headers(), json=form)
        self.assertIn(self.client.put(path, json=form).status_code, (401,403))
        red["hotel"] = -1
        self.assertEqual(put().status_code, 422)
        red["hotel"] = 12500
        res = put()
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(put().status_code, 409)
        form["version"] = res.json()["version"]
        pdf = path + ".pdf?version=" + str(form["version"])
        self.assertIn(self.client.get(pdf).status_code, (401,403))
        amounts = []
        draw = Canvas.drawRightString

        def capture(canvas, x, y, text, *args, **kwargs):
            amounts.append(text)
            return draw(canvas, x, y, text, *args, **kwargs)

        with patch.object(Canvas, "drawRightString", capture):
            result = self.client.get(pdf, headers=self.headers())
        self.assertEqual(amounts.count("$300.00"), 1)
        for expected in ("$1,460.00", "$1,272.50", "$2,732.50", "$3,032.50"):
            self.assertIn(expected, amounts)
        self.assertTrue(result.content.startswith(b"%PDF"))
        self.db.expire_all()
        self.assertEqual(self.c.gross_purse, 1000)
        self.assertEqual(self.c.travel_expense, 200)
        self.assertFalse(self.c.additional_terms)
        workspace = f"/api/boxing/events/{bout.event_id}/workspace"
        def saved():
            return self.client.get(workspace, headers=self.headers()).json()["bouts"][0]["slot_quote"]
        self.assertEqual(saved()["blue"], blue)
        form["enabled"] = False
        res = put()
        self.assertFalse(res.json()["enabled"])
        self.assertEqual(self.client.get(pdf, headers=self.headers()).status_code, 409)
        form.update(enabled=True, version=res.json()["version"])
        self.assertEqual(put().status_code, 200)
        new = BoxingFighter(legal_name="Replacement")
        self.db.add(new)
        self.db.flush()
        bout.blue_fighter_id = new.id
        self.db.commit()
        self.assertTrue(saved()["changed"])
        self.assertNotIn("manager", saved())

    def test_sync_existing_and_future_contract(self):
        self.contract("draft", base=25)
        self.c.additional_terms = "Keep my terms."
        self.db.commit()
        bout = self.db.get(BoxingBout, self.c.bout_id)
        base = f"/api/boxing/bouts/{bout.id}"
        red = dict(fighter_id=bout.red_fighter_id, purse=150000, hotel=12500, travel=25000,
                   per_diem=6000, medicals=8500, other=2500)
        blue = dict(red, fighter_id=bout.blue_fighter_id, purse=80000, hotel=5555)
        form = dict(enabled=True, version=0, red=red, blue=blue)

        def save():
            response = self.client.put(base+"/slot-quote", headers=self.headers(), json=form)
            self.assertEqual(response.status_code, 200, response.text)
            self.db.expire_all()
            form["version"] = response.json()["version"]
            return response.json()["updates"]

        updates = save()
        self.assertTrue(updates["blue"]["pending"])
        self.assertEqual(self.c.hotel_provided, "Yes")
        self.assertEqual(self.c.boxer_paid, 1785)
        self.assertEqual((bout.red_purse, bout.blue_purse), (1500, 800))
        self.assertEqual(self.c.additional_terms, "Keep my terms.")
        red.update(hotel=18900, purse=130000)
        save()
        self.assertEqual(self.c.boxer_paid, 1585)
        self.assertEqual(self.c.additional_terms, "Keep my terms.")
        for side in ("red", "blue"):
            response = self.client.post(base+"/contracts/"+side, headers=self.headers(),
                                        json=dict(travel_expense=250, fighter_terms="Keep my terms."))
            self.assertEqual(response.status_code, 200, response.text)
            contract = response.json()
            self.assertEqual(contract["additional_terms"], "Keep my terms.")
            self.assertEqual(contract["per_diem_total"], 60)

    def test_legacy_slot_line_is_hidden_before_resaving(self):
        from app.matchmaker import routes
        from app.matchmaker.ticket_terms import compose_terms
        from app.fighter_portal.routes import _contract_signature_snapshot
        self.contract("draft")
        terms = compose_terms("", dict(ticket_allocation=True, ticket_face_value="500", fighter_terms="Meet at noon."))
        self.c.additional_terms = terms + "\nSlot expenses (separate from cash payout): hotel $1,250.00, medicals $85.00, other $25.00."
        self.db.commit()
        self.assertEqual(compose_terms(self.c.additional_terms, {}), terms)
        snapshot, _ = _contract_signature_snapshot(self.c)
        self.assertNotIn("Slot expenses", snapshot)
        self.assertIn("Meet at noon.", snapshot)
        with patch.object(routes, "Paragraph", wraps=routes.Paragraph) as paragraphs:
            pdf = self.client.get(f"/api/boxing/contracts/{self.c.id}/official-pdf", headers=self.headers())
        self.assertEqual(pdf.status_code, 200)
        printed = " ".join(str(call.args[0]) for call in paragraphs.call_args_list)
        self.assertIn("Meet at noon.", printed)
        self.assertIn("$500.00", printed)
        self.assertNotIn("Slot expenses", printed)
        self.assertNotIn("$1,250.00", printed)

    @patch("app.matchmaker.slot_quote.email_configured", return_value=True)
    @patch("app.matchmaker.slot_quote.send_email", return_value={"id": "test"})
    def test_manager_email(self, send, configured):
        from base64 import b64decode
        from uuid import uuid4

        self.contract("draft")
        bout = self.db.get(BoxingBout, self.c.bout_id)
        path = f"/api/boxing/bouts/{bout.id}/slot-quote"
        red = dict(fighter_id=bout.red_fighter_id, purse=100000, hotel=0, travel=0,
                   per_diem=0, medicals=0, other=0)
        form = dict(enabled=True, version=0, red=red, blue=dict(red, fighter_id=bout.blue_fighter_id),
                    manager="Example Manager", manager_email="invalid")
        def save():
            return self.client.put(path, headers=self.headers(), json=form)
        self.assertEqual(save().status_code, 422)
        form["manager_email"] = "manager@example.com"
        saved = save()
        self.assertEqual(saved.status_code, 200, saved.text)
        version = saved.json()["version"]
        body = dict(recipient="wrong@example.com", version=version, request_id=str(uuid4()))
        def email():
            return self.client.post(path+"/email", headers=self.headers(), json=body)
        self.assertEqual(email().status_code, 409)
        body["recipient"] = form["manager_email"]
        self.assertIn(self.client.post(path+"/email",json=body).status_code, (401,403))
        pdf = self.client.get(path+".pdf?version="+str(version), headers=self.headers())
        send.assert_not_called()
        res = email()
        self.assertEqual(res.status_code, 200, res.text)
        send.assert_called_once()
        payload = send.call_args.args[0]
        self.assertEqual(payload["to"], ["manager@example.com"])
        self.assertIn("$2,300.00", payload["text"])
        self.assertEqual(b64decode(payload["attachments"][0]["content"]), pdf.content)
        form.update(version=version, manager_email="second@example.com")
        self.assertEqual(save().json()["updates"], {})
        self.assertEqual(email().status_code, 409)
        send.assert_called_once()
