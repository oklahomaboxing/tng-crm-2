"""Isolated amateur event-desk workflows; no real coaches or messages."""

import unittest
from datetime import datetime, timedelta
from urllib.parse import parse_qs, urlsplit
from test_amateur_rosters import AmateurRosterTests
from app.amateurs.event_desk import ClubInvite, ClubRegistration, CoachBoutOffer
from app.amateurs.rosters import AmateurEntry
from app.matchmaker.models import BoxingBout
from app.models import User


class EventDeskTests(unittest.TestCase):
    setUp = AmateurRosterTests.setUp
    tearDown = AmateurRosterTests.tearDown
    headers = AmateurRosterTests.headers
    upload = AmateurRosterTests.upload
    roster = AmateurRosterTests.roster

    def prepare(self):
        self.rid = self.roster()
        self.base = f"/api/amateurs/desk/rosters/{self.rid}"
        r = self.client.put(
            f"/api/amateurs/rosters/{self.rid}/settings",
            headers=self.headers(),
            json={
                "name": "Test amateur show",
                "competition_date": "2027-01-30",
                "version": 1,
            },
        )
        self.assertEqual(r.status_code, 200, r.text)
        run = self.client.post(
            f"/api/amateurs/rosters/{self.rid}/auto-match", headers=self.headers()
        )
        self.assertEqual(run.status_code, 200, run.text)
        self.run = run.json()
        self.p = self.run["proposals"][0]
        self.invites = []
        for club in ["Club One", "Club Two"]:
            r = self.client.post(
                self.base + "/clubs",
                headers=self.headers(),
                json={
                    "club": club,
                    "coach": club + " Coach",
                    "contact": "verified by staff",
                    "verified_coach_contact": True,
                },
            )
            self.assertEqual(r.status_code, 200, r.text)
            self.assertFalse(r.json()["notification_sent"])
            self.invites.append(r.json()["id"])
        self.tokens = self.get_tokens()

    def get_tokens(self):
        rows = self.client.get(self.base, headers=self.headers()).json()["clubs"]
        return {
            c["id"]: parse_qs(urlsplit(c["url"]).fragment)["token"][0]
            for c in rows
            if c["url"]
        }

    def offer(self):
        r = self.client.post(
            self.base + "/offers",
            headers=self.headers(),
            json={
                "run_id": self.run["run_id"],
                "red_entry_id": self.p["red_entry_id"],
                "blue_entry_id": self.p["blue_entry_id"],
                "red_invite_id": self.invites[0],
                "blue_invite_id": self.invites[1],
            },
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.oid = r.json()["id"]

    def portal(self, i=0):
        return self.client.post(
            "/api/amateurs/desk/club/portal",
            json={"token": self.tokens[self.invites[i]]},
        )

    def respond(self, i=0, decision="accepted"):
        current = self.portal(i).json()["offers"][0]
        return self.client.post(
            f"/api/amateurs/desk/club/offers/{self.oid}/reply",
            json={
                "token": self.tokens[self.invites[i]],
                "version": current["version"],
                "decision": decision,
                "reviewed_matchup": True,
                "note": "Reviewed in test only",
            },
        )

    def approve(self):
        o = self.db.get(CoachBoutOffer, self.oid)
        self.db.refresh(o)
        return self.client.put(
            f"/api/amateurs/desk/offers/{o.id}/review",
            headers=self.headers(),
            json={
                "version": o.version,
                "decision": "approve",
                "official_name": "Test OIC",
                "eligibility_reviewed": True,
            },
        )

    def test_complete_coach_and_final_review_is_separate_from_actual_card(self):
        self.prepare()
        before = self.db.query(BoxingBout).count()
        self.offer()
        self.assertEqual(self.approve().status_code, 409)
        self.assertEqual(self.respond().status_code, 200)
        self.assertEqual(self.approve().status_code, 409)
        self.assertEqual(self.respond(1).status_code, 200)
        r = self.approve()
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["status"], "staff_approved")
        self.assertFalse(r.json()["actual_card_changed"])
        self.assertEqual(self.db.query(BoxingBout).count(), before)
        self.assertEqual(self.respond(0, "declined").status_code, 200)
        d = self.client.get(self.base, headers=self.headers()).json()
        self.assertEqual(d["offers"][0]["status"], "declined")
        self.assertEqual(d["summary"]["approved_proposals"], 0)

    def test_club_portal_exposes_limited_opponent_information_only(self):
        self.prepare()
        self.offer()
        r = self.portal()
        self.assertEqual(r.status_code, 200, r.text)
        for forbidden in [
            "2010-02-21",
            "2010-02-20",
            "000123",
            "000124",
            "token_cipher",
            "verified by staff",
        ]:
            self.assertNotIn(forbidden, r.text)
        self.assertIn("no-store", r.headers["cache-control"])
        self.assertEqual(r.json()["club"], "Club One")
        i = self.db.get(ClubInvite, self.invites[0])
        self.assertNotIn(self.tokens[i.id], i.token_cipher)
        self.assertNotEqual(i.token_hash, self.tokens[i.id])
        other = self.client.post(
            self.base + "/clubs",
            headers=self.headers(),
            json={
                "club": "Unrelated Club",
                "coach": "Other Coach",
                "verified_coach_contact": True,
            },
        ).json()["id"]
        token = self.get_tokens()[other]
        r = self.client.post(
            f"/api/amateurs/desk/club/offers/{self.oid}/reply",
            json={
                "token": token,
                "version": 1,
                "decision": "accepted",
                "reviewed_matchup": True,
            },
        )
        self.assertEqual(r.status_code, 404)

    def test_registration_is_pending_idempotent_and_requires_staff_review(self):
        self.prepare()
        count = self.db.query(AmateurEntry).count()
        users = self.db.query(User).count()
        body = {
            "token": self.tokens[self.invites[0]],
            "request_key": "x" * 32,
            "authorized_to_submit": True,
            "athlete": {
                "member_id": "000999",
                "first_name": "New",
                "last_name": "Boxer",
                "dob": "2010-03-01",
                "sex": "MALE",
                "declared_weight": "125lbs",
                "bouts": "3",
                "wins": "1",
                "club": "Another Club",
            },
        }
        for _ in range(2):
            self.assertEqual(
                self.client.post(
                    "/api/amateurs/desk/club/register", json=body
                ).status_code,
                200,
            )
        self.assertEqual(self.db.query(ClubRegistration).count(), 1)
        self.assertEqual(self.db.query(AmateurEntry).count(), count)
        reg = self.db.query(ClubRegistration).one()
        self.assertEqual(reg.data["club"], "Club One")
        r = self.client.put(
            f"/api/amateurs/desk/registrations/{reg.id}",
            headers=self.headers(),
            json={"version": 1, "decision": "accept"},
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.db.refresh(reg)
        entry = (
            self.db.query(AmateurEntry).filter(AmateurEntry.id == reg.entry_id).one()
        )
        self.assertEqual(entry.data["member_id"], "000999")
        self.assertEqual(entry.data["club"], "Club One")
        self.assertEqual(self.db.query(User).count(), users)
        self.assertEqual(
            self.client.put(
                f"/api/amateurs/desk/registrations/{reg.id}",
                headers=self.headers(),
                json={"version": 1, "decision": "accept"},
            ).status_code,
            409,
        )
        d = self.client.get(
            f"/api/amateurs/rosters/{self.rid}", headers=self.headers()
        ).json()
        self.assertTrue(d["last_match"]["stale"])

    def test_changed_roster_and_event_invalidate_offers_and_links(self):
        self.prepare()
        self.offer()
        entry = self.db.get(AmateurEntry, self.p["red_entry_id"])
        r = self.client.put(
            f"/api/amateurs/rosters/{self.rid}/entries/{entry.id}",
            headers=self.headers(),
            json={"version": entry.version, "excluded": True, "data": entry.data},
        )
        self.assertEqual(r.status_code, 200, r.text)
        d = self.client.get(self.base, headers=self.headers()).json()
        self.assertEqual(d["offers"][0]["status"], "stale")
        self.assertEqual(self.portal().json()["offers"], [])
        self.assertEqual(
            self.client.post(
                f"/api/amateurs/desk/club/offers/{self.oid}/reply",
                json={
                    "token": self.tokens[self.invites[0]],
                    "version": 1,
                    "decision": "accepted",
                    "reviewed_matchup": True,
                },
            ).status_code,
            409,
        )
        roster = self.client.get(
            f"/api/amateurs/rosters/{self.rid}", headers=self.headers()
        ).json()
        self.client.put(
            f"/api/amateurs/rosters/{self.rid}/settings",
            headers=self.headers(),
            json={
                "name": "Changed date",
                "competition_date": "2027-02-01",
                "version": roster["version"],
            },
        )
        self.assertEqual(self.portal().status_code, 404)

    def test_reissue_revokes_old_token_and_resets_both_coach_approvals(self):
        self.prepare()
        self.offer()
        self.respond()
        self.respond(1)
        self.approve()
        r = self.client.put(
            f"/api/amateurs/desk/clubs/{self.invites[0]}/link",
            headers=self.headers(),
            json={"active": True},
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.portal().status_code, 404)
        self.tokens = self.get_tokens()
        r = self.portal()
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["offers"], [])
        self.assertEqual(
            self.client.get(self.base, headers=self.headers()).json()["offers"][0][
                "status"
            ],
            "withdrawn",
        )
        self.assertEqual(self.approve().status_code, 409)

    def test_private_staff_routes_and_expired_tokens(self):
        self.prepare()
        self.assertEqual(self.client.get(self.base).status_code, 401)
        for role in ["member", "fighter", "rep"]:
            self.assertEqual(
                self.client.get(self.base, headers=self.headers(role)).status_code, 403
            )
        i = self.db.get(ClubInvite, self.invites[0])
        i.expires_at = datetime.utcnow() - timedelta(seconds=1)
        self.db.commit()
        self.assertEqual(self.portal().status_code, 404)
        self.assertEqual(
            self.client.post(
                "/api/amateurs/desk/club/portal", json={"token": "z" * 43}
            ).status_code,
            404,
        )

    def test_duplicate_boxer_offer_and_wrong_club_are_rejected(self):
        self.prepare()
        self.offer()
        body = {
            "run_id": self.run["run_id"],
            "red_entry_id": self.p["red_entry_id"],
            "blue_entry_id": self.p["blue_entry_id"],
            "red_invite_id": self.invites[0],
            "blue_invite_id": self.invites[1],
        }
        self.assertEqual(
            self.client.post(
                self.base + "/offers", headers=self.headers(), json=body
            ).status_code,
            409,
        )
        body["red_invite_id"] = self.invites[1]
        self.assertEqual(
            self.client.post(
                self.base + "/offers", headers=self.headers(), json=body
            ).status_code,
            422,
        )

    def test_empty_workspace_starts_without_upload_and_retries_are_idempotent(self):
        from app.amateurs.rosters import AmateurRoster
        from app.matchmaker.models import BoxingEvent

        events = self.db.query(BoxingEvent).count()
        body = {
            "name": "New amateur show",
            "competition_date": "2027-04-01",
            "request_key": "w" * 32,
        }
        a = self.client.post(
            "/api/amateurs/desk/rosters", headers=self.headers(), json=body
        )
        b = self.client.post(
            "/api/amateurs/desk/rosters", headers=self.headers(), json=body
        )
        self.assertEqual(a.status_code, 200, a.text)
        self.assertEqual(a.json(), b.json())
        self.assertEqual(self.db.query(AmateurRoster).count(), 1)
        self.assertEqual(self.db.query(AmateurEntry).count(), 0)
        self.assertEqual(self.db.query(BoxingEvent).count(), events)
        self.assertEqual(
            self.client.post(
                "/api/amateurs/desk/rosters",
                headers=self.headers(),
                json={**body, "name": "Changed"},
            ).status_code,
            409,
        )

    def test_declined_offer_cannot_reopen_after_a_replacement_is_created(self):
        self.prepare()
        self.offer()
        old = self.oid
        self.assertEqual(self.respond(0, "declined").status_code, 200)
        self.offer()
        prior = self.db.get(CoachBoutOffer, old)
        self.db.refresh(prior)
        r = self.client.post(
            f"/api/amateurs/desk/club/offers/{old}/reply",
            json={
                "token": self.tokens[self.invites[0]],
                "version": prior.version,
                "decision": "accepted",
                "reviewed_matchup": True,
            },
        )
        self.assertEqual(r.status_code, 409, r.text)
        self.assertEqual(
            self.client.put(
                f"/api/amateurs/desk/clubs/{self.invites[0]}/link",
                headers=self.headers(),
                json={"active": True},
            ).status_code,
            200,
        )
        states = self.client.get(self.base, headers=self.headers()).json()["offers"]
        self.assertTrue(all(x["status"] == "withdrawn" for x in states))
