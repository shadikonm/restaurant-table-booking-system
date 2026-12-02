"""Тесты помощника: разбор свободного текста, диалог брони, API. Запуск: pytest -q"""
import os
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("SECRET_KEY", "unit-test-only-secret-key")
import app as project  # noqa: E402
from assistant_service import classify_intent, extract_slots, handle_message, parse_time  # noqa: E402

NOW = datetime(2026, 11, 25, 18, 0)  # среда


class ParsingTests(unittest.TestCase):
    def test_relative_dates_and_evening_time(self):
        s = extract_slots("Столик завтра в 7 вечера на четверых на террасе", NOW)
        self.assertEqual(s, {"date": "2026-11-26", "time": "19:00", "guests": 4, "zone": "terrace"})

    def test_weekday_and_people(self):
        s = extract_slots("есть свободный стол в пятницу в 19:30 на 2 человек?", NOW)
        self.assertEqual((s["date"], s["time"], s["guests"]), ("2026-11-27", "19:30", 2))

    def test_kazakh_and_english(self):
        kk = extract_slots("ертең 19:00-ге төрт адамға үстел керек", NOW)
        en = extract_slots("table for 3 tomorrow at 8pm", NOW)
        self.assertEqual((kk["date"], kk["guests"]), ("2026-11-26", 4))
        self.assertEqual((en["time"], en["guests"]), ("20:00", 3))

    def test_date_with_month_name_and_dotted(self):
        self.assertEqual(extract_slots("5 декабря в 20 нас 6", NOW)["date"], "2026-12-05")
        s = extract_slots("05.12 в 18:30 на двоих", NOW)
        self.assertEqual((s["date"], s["time"]), ("2026-12-05", "18:30"))

    def test_phone_normalized(self):
        self.assertEqual(extract_slots("8 707 123 45 67", NOW)["phone"], "+77071234567")

    def test_time_requires_context(self):
        self.assertIsNone(parse_time("на 4 человека"))

    def test_intents(self):
        cases = {
            "Нужен ли депозит?": "payment",
            "как отменить бронь": "cancel",
            "что посоветуете из десертов": "recommend",
            "сколько у вас столов на террасе": "tables",
            "до скольки вы работаете": "hours",
            "завтра в 19 на двоих": "booking",
            "есть свободные места сегодня в 20:00 на 3": "availability",
            "расскажи анекдот": "other",
        }
        for text, intent in cases.items():
            with self.subTest(text=text):
                self.assertEqual(classify_intent(text), intent)


class DialogTests(unittest.TestCase):
    def ctx(self, free=True):
        self.created = []

        def check(d, t, g, z=None):
            if free and t != "19:00":
                return {"table": 12 if z == "terrace" else 3, "zone": z or "hall", "deposit": g > 4}
            return {"table": None, "alternatives": ["18:30", "19:30"] if free else []}

        def create(payload):
            self.created.append(payload)
            return {"success": True, "reservation_id": 7, "payment_required": payload["guests"] > 4,
                    "payment_url": "/payment/7"}
        return {"language": "ru", "now": NOW, "menu": [{"name": "Тирамису", "category": "Десерты", "price": 2600}],
                "check_slot": check, "create_booking": create}

    def run_dialog(self, messages, ctx):
        state, answers = None, []
        for m in messages:
            r, state = handle_message(m, state, ctx)
            answers.append(r)
        return answers

    def test_full_booking_with_alternative_time(self):
        ctx = self.ctx()
        a = self.run_dialog(["Хочу столик завтра в 19:00 на четверых", "19:30", "Шадияра", "+77071234567", "да"], ctx)
        self.assertIn("свободных столов нет", a[0]["answer"])
        self.assertIn("19:30", a[0]["chips"])
        self.assertIn("стол №3", a[1]["answer"])
        self.assertIn("Оформляю?", a[3]["answer"])
        self.assertIn("Бронь №7 подтверждена", a[4]["answer"])
        self.assertEqual(self.created[0]["reservation_time"], "19:30")

    def test_question_inside_flow_keeps_booking(self):
        a = self.run_dialog(["забронировать стол", "а что из десертов есть?"], self.ctx())
        self.assertIn("Тирамису", a[1]["answer"])
        self.assertIn("Продолжим бронь?", a[1]["answer"])

    def test_stop_and_invalid_guests(self):
        a = self.run_dialog(["завтра в 20:00 на 9 человек", "стоп"], self.ctx())
        self.assertIn("1–6", a[0]["answer"])
        self.assertIn("остановлено", a[1]["answer"])

    def test_deposit_link_for_large_party(self):
        a = self.run_dialog(["завтра в 20:00 на 6 человек", "Аня", "+77071234567", "да"], self.ctx())
        self.assertIn("депозит", a[2]["answer"])
        self.assertEqual(a[3]["action"]["url"], "/payment/7")

    def test_logged_in_user_skips_name_and_phone(self):
        ctx = self.ctx()
        ctx["user"] = {"name": "Зарина", "phone": "+77011112233"}
        a = self.run_dialog(["столик завтра в 20:00 на двоих"], ctx)
        self.assertIn("Зарина", a[0]["answer"])

    def test_english_reply(self):
        ctx = self.ctx()
        ctx["language"] = "en"
        a = self.run_dialog(["Do I need a deposit?"], ctx)
        self.assertIn("deposit", a[0]["answer"].lower())


class AssistantApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_db = project.DATABASE
        project.DATABASE = str(Path(self.tmp.name) / "test.db")
        project.app.config.update(TESTING=True)
        project.init_db()
        self.client = project.app.test_client()
        self.mail = patch.object(project, "send_booking_email", return_value=True)
        self.mail.start()
        with self.client.session_transaction() as sess:
            sess["_csrf_token"] = "test-token"
        self.date = (datetime.now() + timedelta(days=3)).strftime("%d.%m.%Y")

    def tearDown(self):
        self.mail.stop()
        project.DATABASE = self.old_db
        self.tmp.cleanup()

    def chat(self, message, language="ru"):
        return self.client.post("/api/assistant/chat", json={"message": message, "language": language},
                                headers={"X-CSRF-Token": "test-token"})

    def test_chat_creates_real_booking(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": "", "OLLAMA_MODEL": ""}):
            self.assertEqual(self.chat(f"столик {self.date} в 19:00 на двоих").status_code, 200)
            self.chat("Жанерке")
            self.chat("+7 707 765 43 21")
            done = self.chat("да").json
        self.assertTrue(done["success"])
        self.assertIn("подтверждена", done["answer"])
        with project.closing(project.db()) as conn:
            row = conn.execute("SELECT customer_name, reservation_time, guests FROM reservations").fetchone()
        self.assertEqual(tuple(row), ("Жанерке", "19:00", 2))

    def test_chat_requires_csrf_and_limits_length(self):
        no_token = self.client.post("/api/assistant/chat", json={"message": "привет"})
        self.assertEqual(no_token.status_code, 403)
        self.assertEqual(self.chat("x" * 501).status_code, 400)

    def test_reservation_outside_hours_rejected(self):
        data = {"customer_name": "Test", "phone": "+77071234567", "table_number": 1, "guests": 2,
                "reservation_date": (datetime.now() + timedelta(days=2)).strftime("%Y-%m-%d"),
                "reservation_time": "03:00", "preorder": [], "special_requests": []}
        r = self.client.post("/api/reservations", json=data, headers={"X-CSRF-Token": "test-token"})
        self.assertEqual(r.status_code, 400)


if __name__ == "__main__":
    unittest.main()


class ProductionConfigTests(unittest.TestCase):
    def test_production_refuses_demo_password(self):
        import importlib
        import subprocess
        import sys
        env = {**os.environ, "APP_ENV": "production", "SECRET_KEY": "x" * 32, "ADMIN_PASSWORD": "admin123"}
        code = "import sys; sys.path.insert(0, 'src'); import app"
        result = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True,
                                cwd=str(Path(__file__).resolve().parents[1]))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("APP_ENV=production", result.stderr)
        importlib.invalidate_caches()
