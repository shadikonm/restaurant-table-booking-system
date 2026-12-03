"""Генератор обезличенных тестовых данных с фиксированным зерном (ЛЗ 11).
Реальные персональные данные в тестовой среде запрещены (docs/qa/test-plan.md, §3).
  python scripts/gen_test_data.py --db /tmp/test.db --users 50 --bookings 300 --seed 42
"""
import argparse
import os
import random
import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

NAMES = ["Тестовый Гость", "Test Guest", "Сынақ Қонақ", "Гость Демо", "Demo User"]
SLOTS = [f"{h:02d}:{m:02d}" for h in range(12, 23) for m in (0, 30) if (h, m) <= (22, 0)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True)
    ap.add_argument("--users", type=int, default=50)
    ap.add_argument("--bookings", type=int, default=300)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    os.environ["DATABASE_PATH"] = args.db
    import app
    app.DATABASE = args.db
    app.init_db()
    rnd = random.Random(args.seed)
    con = sqlite3.connect(args.db)
    from werkzeug.security import generate_password_hash
    pw = generate_password_hash("Test12345!")
    for i in range(args.users):
        con.execute("INSERT OR IGNORE INTO users (name, phone, email, password_hash) VALUES (?,?,?,?)",
                    (f"{rnd.choice(NAMES)} {i:03d}", f"+7700000{i:04d}", f"user{i:03d}@example.test", pw))
    statuses = ["confirmed"] * 6 + ["completed"] * 3 + ["cancelled"]
    for _ in range(args.bookings):
        table = rnd.randint(1, 16)
        guests = rnd.randint(1, app.TABLES[table])
        day = date.today() + timedelta(days=rnd.randint(-30, 30))
        con.execute("INSERT INTO reservations (table_number, customer_name, phone, guests, reservation_date, reservation_time, status)"
                    " VALUES (?,?,?,?,?,?,?)", (table, f"Тест {rnd.randint(1, 999):03d}", f"+7701{rnd.randint(0, 9999999):07d}",
                                                guests, day.isoformat(), rnd.choice(SLOTS), rnd.choice(statuses)))
    con.commit()
    print(f"Готово: {args.users} пользователей, {args.bookings} броней, seed={args.seed} → {args.db}")


if __name__ == "__main__":
    main()
