"""Быстрый нагрузочный замер без k6/Locust (только стандартная библиотека).
Используется, когда k6 не установлен. Пример:
  python scripts/quick_load.py --base http://127.0.0.1:5001 --users 30 --seconds 60
Печатает p50/p95/p99 и долю ошибок по каждому адресу. Запускать только против своего локального сервера.
"""
import argparse
import statistics
import threading
import time
import urllib.request
from datetime import date, timedelta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:5001")
    ap.add_argument("--users", type=int, default=30)
    ap.add_argument("--seconds", type=int, default=60)
    args = ap.parse_args()
    if not args.base.startswith(("http://127.0.0.1", "http://localhost")):
        raise SystemExit("Безопасность: только локальный сервер.")
    d = (date.today() + timedelta(days=3)).isoformat()
    paths = ["/", "/api/menu", f"/api/availability?date={d}&time=19:00&guests=2", "/health"]
    results = {p: [] for p in paths}
    errors = {p: 0 for p in paths}
    lock = threading.Lock()
    stop = time.time() + args.seconds

    def user():
        while time.time() < stop:
            for p in paths:
                t0 = time.perf_counter()
                try:
                    with urllib.request.urlopen(args.base + p, timeout=10) as r:
                        r.read()
                        ok = r.status == 200
                except Exception:
                    ok = False
                ms = (time.perf_counter() - t0) * 1000
                with lock:
                    results[p].append(ms)
                    errors[p] += 0 if ok else 1
            time.sleep(1)

    threads = [threading.Thread(target=user) for _ in range(args.users)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    total = sum(len(v) for v in results.values())
    print(f"Пользователей: {args.users}, длительность: {args.seconds} с, запросов: {total}, RPS ≈ {total / args.seconds:.1f}")
    print(f"{'адрес':55s} {'n':>5s} {'p50':>7s} {'p95':>7s} {'p99':>7s} {'ошибок':>7s}")
    for p, v in results.items():
        v = sorted(v)
        q = statistics.quantiles(v, n=100) if len(v) > 1 else [v[0]] * 99
        print(f"{p[:55]:55s} {len(v):5d} {q[49]:7.1f} {q[94]:7.1f} {q[98]:7.1f} {errors[p] / max(len(v), 1):7.2%}")


if __name__ == "__main__":
    main()
