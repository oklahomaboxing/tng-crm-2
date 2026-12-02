import unittest
import test_stabilization as support
from app.fighter_portal.models import FighterPortalVideo


class MemberVideoLibraryTests(unittest.TestCase):
    headers = support.StabilizationTests.headers

    def setUp(self):
        support.StabilizationTests.setUp(self)
        self.approved = FighterPortalVideo(
            youtube_video_id="DEMO1234567",
            youtube_url="https://www.youtube.com/watch?v=DEMO1234567",
            title="DEMO approved training",
            category="training",
            approved=True,
            sort_order=2,
        )
        self.private = FighterPortalVideo(
            youtube_video_id="DEMO7654321",
            youtube_url="https://www.youtube.com/watch?v=DEMO7654321",
            title="Unapproved draft",
            category="fight",
            approved=False,
        )
        self.db.add_all([self.approved, self.private])
        self.db.commit()

    def tearDown(self):
        support.StabilizationTests.tearDown(self)

    def test_linked_member_gets_only_shared_approved_library(self):
        r = self.client.get("/api/member/me/videos", headers=self.headers("member"))
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual([v["id"] for v in r.json()["videos"]], [self.approved.id])
        self.assertNotIn("approved", r.json()["videos"][0])

    def test_staff_member_profile_has_same_approved_library(self):
        for role in ["admin", "staff"]:
            r = self.client.get(
                f"/api/member/admin/{self.member.id}/videos", headers=self.headers(role)
            )
            self.assertEqual(r.status_code, 200, r.text)
            self.assertEqual([v["id"] for v in r.json()["videos"]], [self.approved.id])

    def test_role_and_member_boundaries(self):
        path = f"/api/member/admin/{self.member.id}/videos"
        self.assertEqual(self.client.get(path).status_code, 401)
        self.assertEqual(
            self.client.get(path, headers=self.headers("member")).status_code, 403
        )
        self.assertEqual(
            self.client.get(path, headers=self.headers("rep")).status_code, 403
        )
        self.assertEqual(
            self.client.get(
                "/api/member/me/videos", headers=self.headers("fighter")
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(
                "/api/member/admin/999999/videos", headers=self.headers()
            ).status_code,
            404,
        )

    def test_unapproving_removes_video_from_both_member_views(self):
        self.approved.approved = False
        self.db.commit()
        for path, role in [
            ("/api/member/me/videos", "member"),
            (f"/api/member/admin/{self.member.id}/videos", "staff"),
        ]:
            self.assertEqual(
                self.client.get(path, headers=self.headers(role)).json()["videos"], []
            )


if __name__ == "__main__":
    unittest.main()
