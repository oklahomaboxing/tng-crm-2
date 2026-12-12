import unittest

import test_stabilization as support
from app.ticketing.models import EventSeller
from app.fighter_portal.models import FighterAccount
from app.matchmaker.models import BoxingBout, BoxingEvent, BoxingFighter


class FighterLoginStatusTests(unittest.TestCase):
    setUp = support.StabilizationTests.setUp
    tearDown = support.StabilizationTests.tearDown
    headers = support.StabilizationTests.headers

    def test_login_without_ticket_seller_or_email(self):
        red = BoxingFighter(legal_name="Red")
        blue = BoxingFighter(legal_name="Blue")
        event = BoxingEvent(name="Test", slug="test", event_date="2027-01-30")
        self.db.add_all([red, blue, event])
        self.db.flush()
        self.db.add(FighterAccount(fighter_id=red.id, user_id=self.users["fighter"].id))
        self.db.add(BoxingBout(event_id=event.id, red_fighter_id=red.id, blue_fighter_id=blue.id))
        self.db.commit()
        # Simulate an older bout missing the automatically created seller links.
        self.db.query(EventSeller).filter_by(event_id=event.id).delete()
        self.db.commit()
        headers = self.headers("admin")
        roster = self.client.get("/api/boxing/fighters", headers=headers).json()
        self.assertEqual({f["id"]: f["activated"] for f in roster}, {red.id: True, blue.id: False})
        rows = self.client.get(f"/api/boxing/events/{event.id}/bout-selling", headers=headers).json()
        self.assertEqual({r["fighter_id"]: r["portal_ready"] for r in rows}, {red.id: True, blue.id: False})
        self.assertFalse(any(r["active"] for r in rows))


if __name__ == "__main__":
    unittest.main()
