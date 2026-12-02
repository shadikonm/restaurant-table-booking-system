"""TABLE Pay: оплата по QR с телефона, разделение депозита, чек, календарь, обзор дня."""
import os
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("SECRET_KEY", "unit-test-only-secret-key")
import app as project  # noqa: E402
import payments  # noqa: E402


class TablePayTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_db = project.DATABASE
        project.DATABASE = str(Path(self.tmp.name) / "test.db")
        project.app.config.update(TESTING=True)
        project.init_db()
        self.mail = patch.object(project, "send_booking_email", return_value=True)
        self.mail.start()
        self.guest = project.app.test_client()
        with self.guest.session_transaction() as s:
            s["_csrf_token"] = "t"
        self.date = (datetime.now() + timedelta(days=3)).strftime("%Y-%m-%d")
        r = self.guest.post("/api/reservations", headers={"X-CSRF-Token": "t"}, json={
            "customer_name": "Тест Гость", "phone": "+77071234567", "table_number": 4, "guests": 5,
            "reservation_date": self.date, "reservation_time": "20:00", "preorder": [], "special_requests": []})
        self.assertEqual(r.status_code, 200, r.get_data(as_text=True))
        self.rid = r.json["reservation_id"]
        self.phone = project.app.test_client()          # телефон — отдельная сессия, без входа

    def tearDown(self):
        self.mail.stop()
        project.DATABASE = self.old_db
        self.tmp.cleanup()

    def state(self, qr=1):
        return self.guest.get(f"/api/payment/{self.rid}/state?qr={qr}").json

    def phone_pay(self, url):
        path = url.split("://", 1)[1].split("/", 1)[1]
        page = self.phone.get("/" + path)
        self.assertEqual(page.status_code, 200)
        with self.phone.session_transaction() as s:
            token = s["_csrf_token"]
        return self.phone.post("/" + path + "/confirm", headers={"X-CSRF-Token": token}, json={"method": "card"})

    def test_qr_scan_then_pay_confirms_booking(self):
        st = self.state()
        self.assertEqual(len(st["parts"]), 1)
        self.assertIn("<svg", st["parts"][0]["qr"])
        path = st["parts"][0]["url"].split("://", 1)[1].split("/", 1)[1]
        self.phone.get("/" + path)
        self.assertEqual(self.state(0)["parts"][0]["status"], "scanned")
        r = self.phone_pay(st["parts"][0]["url"])
        self.assertTrue(r.json["success"])
        st = self.state(0)
        self.assertEqual((st["payment_status"], st["status"]), ("paid", "confirmed"))
        again = self.phone_pay(st["parts"][0]["url"])
        self.assertTrue(again.json.get("already"))          # повторная оплата не списывает второй раз

    def test_split_into_three_parts(self):
        r = self.guest.post(f"/api/payment/{self.rid}/split", headers={"X-CSRF-Token": "t"}, json={"parts": 3})
        amounts = [p["amount"] for p in r.json["parts"]]
        self.assertEqual((amounts, sum(amounts)), ([1667, 1667, 1666], 5000))
        self.phone_pay(r.json["parts"][0]["url"])
        st = self.state(0)
        self.assertEqual((st["paid"], st["payment_status"]), (1667, "unpaid"))
        blocked = self.guest.post(f"/api/payment/{self.rid}/split", headers={"X-CSRF-Token": "t"}, json={"parts": 2})
        self.assertEqual(blocked.status_code, 409)
        for p in st["parts"][1:]:
            self.phone_pay(p["url"])
        self.assertEqual(self.state(0)["payment_status"], "paid")

    def test_split_limited_by_guests_and_access(self):
        bad = self.guest.post(f"/api/payment/{self.rid}/split", headers={"X-CSRF-Token": "t"}, json={"parts": 7})
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(self.phone.get(f"/api/payment/{self.rid}/state").status_code, 403)

    def test_decline_issues_new_link(self):
        url = self.state()["parts"][0]["url"]
        path = "/" + url.split("://", 1)[1].split("/", 1)[1]
        self.phone.get(path)
        with self.phone.session_transaction() as s:
            token = s["_csrf_token"]
        self.phone.post(path + "/decline", headers={"X-CSRF-Token": token})
        st = self.state()
        self.assertEqual(len(st["parts"]), 1)
        self.assertNotEqual(st["parts"][0]["url"], url)
        self.assertEqual(self.phone_pay(url).status_code, 409)

    def test_expired_booking_cannot_be_paid(self):
        url = self.state()["parts"][0]["url"]
        with project.closing(project.db()) as c:
            c.execute("UPDATE reservations SET payment_deadline='2000-01-01 00:00:00' WHERE id=?", (self.rid,))
            c.commit()
        self.assertEqual(self.phone_pay(url).status_code, 409)

    def test_receipt_has_checkin_qr_and_calendar(self):
        self.phone_pay(self.state()["parts"][0]["url"])
        page = self.guest.get(f"/payment/{self.rid}/success").get_data(as_text=True)
        self.assertIn("Покажите на входе", page)
        self.assertIn("<svg", page)
        ics = self.guest.get(f"/payment/{self.rid}/calendar.ics")
        self.assertIn("BEGIN:VEVENT", ics.get_data(as_text=True))
        code = payments.signer
        with project.app.test_request_context():
            link = project.app.url_for("table_pay.checkin", code=code().dumps(self.rid))
        anon = project.app.test_client().get(link).get_data(as_text=True)
        self.assertIn("Подтверждена", anon)
        self.assertNotIn("+77071234567", anon)               # телефон гостя на странице проверки не показывается

    def test_day_overview(self):
        r = self.guest.get(f"/api/day-overview?date={self.date}&guests=2").json
        self.assertEqual(len(r["slots"]), 21)
        at20 = next(s for s in r["slots"] if s["time"] == "20:00")
        self.assertEqual(at20["free"], r["suitable"] - 1)    # стол №4 занят нашей бронью
        self.assertEqual(self.guest.get("/api/day-overview?date=x&guests=2").status_code, 400)

    def test_split_amounts(self):
        self.assertEqual(payments.split_amounts(5000, 6), [834, 834, 833, 833, 833, 833])


if __name__ == "__main__":
    unittest.main()
