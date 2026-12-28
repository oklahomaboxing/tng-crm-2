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
