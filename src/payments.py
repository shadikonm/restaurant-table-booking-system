"""TABLE Pay — демонстрационная оплата депозита с телефона по QR.

Как это работает:
1. Страница оплаты на компьютере показывает QR со ссылкой вида http://<IP-компьютера>:5001/pay/m/<токен>.
2. Гость сканирует QR телефоном (телефон и компьютер в одной Wi-Fi сети), открывается мобильная
   страница «TABLE Pay · демо» с суммой и деталями брони. Компьютер сразу видит «QR отсканирован».
3. Гость нажимает «Оплатить» — на телефоне появляется «Оплачено», а страница на компьютере
   сама переходит к чеку. Деньги не списываются.
Дополнительно: разделение депозита на части между гостями (каждый платит по своему QR),
QR для отметки прихода в чеке, файл календаря .ics, обзор свободных столов по времени дня.
"""
from __future__ import annotations

import os
import secrets
import socket
from datetime import datetime, timedelta
from functools import wraps

from flask import Blueprint, Response, abort, jsonify, render_template, request, session, url_for
from itsdangerous import BadSignature, URLSafeSerializer
from markupsafe import Markup

bp = Blueprint("table_pay", __name__)
H: dict = {}            # вспомогательные функции приложения (передаются в register)
DEPOSIT = 5000
MAX_PARTS = 6


def register(app, **helpers):
    """Подключает модуль к приложению. helpers: db, can_view_payment, requires_deposit,
    expire_unpaid_bookings, get_reservation_preorder, send_booking_email, email_for_user,
    tables, open_slots, find_free_count."""
    H.update(helpers)
    app.register_blueprint(bp)


def init_schema():
    con = H["db"]()
    con.execute(
        """CREATE TABLE IF NOT EXISTS payment_parts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            reservation_id INTEGER NOT NULL,
            token TEXT NOT NULL UNIQUE,
            part_no INTEGER NOT NULL,
            parts_total INTEGER NOT NULL,
            amount INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL,
            scanned_at TEXT,
            paid_at TEXT,
            device TEXT
        )"""
    )
    con.execute("CREATE INDEX IF NOT EXISTS idx_payment_parts_res ON payment_parts(reservation_id)")
    con.commit()
    con.close()


# ---------------------------------------------------------------------------
# QR-код в SVG (кодировщик QR из reportlab, без внешних библиотек)
# ---------------------------------------------------------------------------
def qr_svg(data: str, size: int = 220, dark: str = "#1d1a16", light: str = "#ffffff") -> Markup:
    from reportlab.graphics.barcode.qr import QrCodeWidget
    widget = QrCodeWidget(data, barLevel="M")
    widget.qr.make()
    modules = widget.qr.modules
    n = len(modules)
    border = 3
    total = n + border * 2
    path = []
    for r, row in enumerate(modules):
        c = 0
        while c < n:
            if row[c]:
                start = c
                while c < n and row[c]:
                    c += 1
                path.append(f"M{start + border},{r + border}h{c - start}v1h-{c - start}z")
            else:
                c += 1
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total} {total}" width="{size}" height="{size}" '
           f'shape-rendering="crispEdges" role="img" aria-label="QR-код"><rect width="{total}" height="{total}" fill="{light}"/>'
           f'<path d="{"".join(path)}" fill="{dark}"/></svg>')
    return Markup(svg)


# ---------------------------------------------------------------------------
# Адрес, доступный с телефона
# ---------------------------------------------------------------------------
def lan_ip() -> str | None:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))   # пакет не отправляется, нужен только выбор интерфейса
        ip = s.getsockname()[0]
        s.close()
        return None if ip.startswith("127.") else ip
    except OSError:
        return None


def public_base() -> tuple[str, bool]:
    """Возвращает (базовый адрес для QR, доступен ли он с телефона)."""
    env = os.environ.get("PUBLIC_BASE_URL", "").strip()
    if env:
        return env.rstrip("/"), True
    hostname, _, port = request.host.partition(":")
    bound = os.environ.get("HOST", "0.0.0.0")
    if hostname in ("127.0.0.1", "localhost", "::1"):
        ip = lan_ip()
        if ip:
            return f"{request.scheme}://{ip}:{port or 80}", bound != "127.0.0.1"
        return request.host_url.rstrip("/"), False
    return request.host_url.rstrip("/"), True


# ---------------------------------------------------------------------------
# Части депозита
# ---------------------------------------------------------------------------
def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def split_amounts(total: int, parts: int) -> list[int]:
    base = total // parts
    rest = total - base * parts
    return [base + (1 if i < rest else 0) for i in range(parts)]


def get_parts(con, rid):
    return [dict(r) for r in con.execute(
        "SELECT * FROM payment_parts WHERE reservation_id=? AND status NOT IN ('cancelled','declined') ORDER BY part_no", (rid,))]


def ensure_parts(con, rid, parts: int | None = None):
    current = get_parts(con, rid)
    if current and (parts is None or parts == current[0]["parts_total"]):
        return current
    if any(p["status"] == "paid" for p in current):
        return current
    con.execute("UPDATE payment_parts SET status='cancelled' WHERE reservation_id=? AND status!='paid'", (rid,))
    parts = parts or 1
    for i, amount in enumerate(split_amounts(DEPOSIT, parts), start=1):
        con.execute(
            "INSERT INTO payment_parts (reservation_id, token, part_no, parts_total, amount, created_at) VALUES (?,?,?,?,?,?)",
            (rid, secrets.token_urlsafe(18), i, parts, amount, now()))
    con.commit()
    return get_parts(con, rid)


def load_reservation(con, rid):
    return con.execute("SELECT * FROM reservations WHERE id=?", (rid,)).fetchone()


def seconds_left(reservation) -> int | None:
    deadline = reservation["payment_deadline"] if "payment_deadline" in reservation.keys() else None
    if not deadline:
        return None
    try:
        left = datetime.strptime(deadline, "%Y-%m-%d %H:%M:%S") - datetime.now()
    except ValueError:
        return None
    return max(0, int(left.total_seconds()))


def finalize_if_complete(con, reservation, method="qr_phone"):
    """Если все части оплачены — бронь подтверждается (одна транзакция, повторная оплата невозможна)."""
    parts = get_parts(con, reservation["id"])
    paid = sum(p["amount"] for p in parts if p["status"] == "paid")
    if paid >= DEPOSIT and reservation["status"] == "pending_payment":
        method = "qr_split" if parts and parts[0]["parts_total"] > 1 else method
        cur = con.execute(
            """UPDATE reservations SET payment_status='paid', status='confirmed', payment_deadline=NULL,
               payment_method=?, paid_at=? WHERE id=? AND status='pending_payment'""",
            (method, now(), reservation["id"]))
        con.commit()
        if cur.rowcount:
            try:
                recipient = H["email_for_user"](con, reservation["user_id"])
                H["send_booking_email"](recipient, "Бронирование TABLE подтверждено",
                                        f"Бронь №{reservation['id']}: стол №{reservation['table_number']}, "
                                        f"{reservation['reservation_date']} в {reservation['reservation_time']}.")
            except Exception:  # почта не должна ломать оплату
                pass
    return paid


def state_payload(con, reservation, with_qr=True):
    base, reachable = public_base()
    parts = get_parts(con, reservation["id"]) if reservation["status"] == "pending_payment" or \
        reservation["payment_status"] == "paid" else []
    if reservation["status"] == "pending_payment" and not parts:
        parts = ensure_parts(con, reservation["id"])
    out_parts = []
    for p in parts:
        url = f"{base}{url_for('table_pay.mobile', token=p['token'])}"
        item = {"no": p["part_no"], "of": p["parts_total"], "amount": p["amount"], "status": p["status"],
                "url": url, "local_url": url_for("table_pay.mobile", token=p["token"])}
        if with_qr and p["status"] != "paid":
            item["qr"] = str(qr_svg(url, 200))
        out_parts.append(item)
    paid = sum(p["amount"] for p in parts if p["status"] == "paid")
    return {
        "success": True, "reservation_id": reservation["id"], "status": reservation["status"],
        "payment_status": reservation["payment_status"], "amount": DEPOSIT, "paid": paid,
        "seconds_left": seconds_left(reservation), "parts": out_parts,
        "phone_reachable": reachable, "base_url": base,
        "success_url": url_for("payment_success", rid=reservation["id"]),
        "max_parts": max(1, min(MAX_PARTS, int(reservation["guests"]))),
    }


def viewer_required(f):
    @wraps(f)
    def wrapper(rid, *a, **kw):
        con = H["db"]()
        reservation = load_reservation(con, rid)
        if not H["can_view_payment"](reservation):
            con.close()
            return jsonify(success=False, message="Нет доступа к этой оплате."), 403
        try:
            return f(con, reservation, *a, **kw)
        finally:
            con.close()
    return wrapper


@bp.get("/api/payment/<int:rid>/state")
@viewer_required
def api_state(con, reservation):
    H["expire_unpaid_bookings"]()
    reservation = load_reservation(con, reservation["id"])
    return jsonify(state_payload(con, reservation, with_qr=request.args.get("qr", "1") == "1"))


@bp.post("/api/payment/<int:rid>/split")
@viewer_required
def api_split(con, reservation):
    if reservation["status"] != "pending_payment":
        return jsonify(success=False, message="Бронь не ожидает оплаты."), 409
    try:
        parts = int((request.get_json(silent=True) or {}).get("parts", 1))
    except (TypeError, ValueError):
        parts = 0
    max_parts = max(1, min(MAX_PARTS, int(reservation["guests"])))
    if not 1 <= parts <= max_parts:
        return jsonify(success=False, message=f"Можно разделить на 1–{max_parts} частей."), 400
    current = get_parts(con, reservation["id"])
    if any(p["status"] == "paid" for p in current):
        return jsonify(success=False, message="Часть депозита уже оплачена — разделение изменить нельзя."), 409
    ensure_parts(con, reservation["id"], parts)
    return jsonify(state_payload(con, reservation))


# ---------------------------------------------------------------------------
# Мобильная страница оплаты (открывается по QR)
# ---------------------------------------------------------------------------
def part_by_token(con, token):
    row = con.execute("SELECT * FROM payment_parts WHERE token=?", (token,)).fetchone()
    if not row:
        return None, None
    return dict(row), load_reservation(con, row["reservation_id"])


@bp.get("/pay/m/<token>")
def mobile(token):
    H["expire_unpaid_bookings"]()
    con = H["db"]()
    part, reservation = part_by_token(con, token)
    if not part:
        con.close()
        abort(404)
    if part["status"] == "pending" and reservation["status"] == "pending_payment":
        ua = (request.headers.get("User-Agent") or "")
        device = "iPhone" if "iPhone" in ua else "Android" if "Android" in ua else "телефон" if "Mobile" in ua else "браузер"
        con.execute("UPDATE payment_parts SET status='scanned', scanned_at=?, device=? WHERE id=?", (now(), device, part["id"]))
        con.commit()
        part["status"] = "scanned"
    preorder_items, preorder_total = H["get_reservation_preorder"](con, reservation["id"])
    con.close()
    return render_template("pay_mobile.html", part=part, r=reservation, token=token,
                           preorder_total=preorder_total, seconds_left=seconds_left(reservation))


@bp.post("/pay/m/<token>/confirm")
def mobile_confirm(token):
    con = H["db"]()
    try:
        part, reservation = part_by_token(con, token)
        if not part:
            return jsonify(success=False, message="Ссылка оплаты не найдена."), 404
        H["expire_unpaid_bookings"]()
        reservation = load_reservation(con, reservation["id"])
        if part["status"] == "paid":
            return jsonify(success=True, already=True, receipt=f"TP-{reservation['id']}-{part['part_no']}")
        if part["status"] in ("cancelled", "declined"):
            return jsonify(success=False, message="Эта ссылка больше не действует. Отсканируйте новый QR."), 409
        if reservation["status"] != "pending_payment":
            msg = "Время на оплату истекло, бронь отменена." if reservation["status"] == "cancelled" else "Бронь не ожидает оплаты."
            return jsonify(success=False, message=msg), 409
        method = (request.get_json(silent=True) or {}).get("method", "card")
        con.execute("UPDATE payment_parts SET status='paid', paid_at=? WHERE id=? AND status IN ('pending','scanned')",
                    (now(), part["id"]))
        con.commit()
        paid = finalize_if_complete(con, reservation, "qr_phone" if method != "wallet" else "qr_wallet")
        return jsonify(success=True, receipt=f"TP-{reservation['id']}-{part['part_no']}", paid=paid, amount=DEPOSIT,
                       part_amount=part["amount"])
    finally:
        con.close()


@bp.post("/pay/m/<token>/decline")
def mobile_decline(token):
    con = H["db"]()
    try:
        part, _ = part_by_token(con, token)
        if not part:
            return jsonify(success=False), 404
        if part["status"] in ("pending", "scanned"):
            con.execute("UPDATE payment_parts SET status='declined' WHERE id=?", (part["id"],))
            # вместо отклонённой части сразу выпускаем новую ссылку с той же суммой
            con.execute("INSERT INTO payment_parts (reservation_id, token, part_no, parts_total, amount, created_at) VALUES (?,?,?,?,?,?)",
                        (part["reservation_id"], secrets.token_urlsafe(18), part["part_no"], part["parts_total"], part["amount"], now()))
            con.commit()
        return jsonify(success=True)
    finally:
        con.close()


# ---------------------------------------------------------------------------
# Отметка прихода по QR из чека и календарь
# ---------------------------------------------------------------------------
def signer():
    from flask import current_app
    return URLSafeSerializer(current_app.secret_key, salt="table-checkin")


def checkin_url(rid: int) -> str:
    base, _ = public_base()
    return f"{base}{url_for('table_pay.checkin', code=signer().dumps(rid))}"


@bp.route("/booking/check/<code>", methods=["GET", "POST"])
def checkin(code):
    try:
        rid = int(signer().loads(code))
    except (BadSignature, ValueError, TypeError):
        abort(404)
    con = H["db"]()
    reservation = load_reservation(con, rid)
    if not reservation:
        con.close()
        abort(404)
    message = None
    is_admin = bool(session.get("admin_logged_in"))
    if request.method == "POST":
        if not is_admin:
            con.close()
            abort(403)
        if reservation["status"] == "confirmed":
            con.execute("UPDATE reservations SET status='arrived' WHERE id=? AND status='confirmed'", (rid,))
            H["add_admin_log"](con, "status", "reservation", rid, "Гость отмечен по QR из чека", "confirmed", "arrived")
            con.commit()
            message = "Гость отмечен как пришедший."
        reservation = load_reservation(con, rid)
    con.close()
    first_name = (reservation["customer_name"] or "Гость").split()[0]
    return render_template("checkin.html", r=reservation, first_name=first_name, is_admin=is_admin, message=message)


@bp.get("/payment/<int:rid>/calendar.ics")
@viewer_required
def calendar(con, reservation):
    start = datetime.strptime(f"{reservation['reservation_date']} {reservation['reservation_time']}", "%Y-%m-%d %H:%M")
    end = start + timedelta(hours=2)
    fmt = "%Y%m%dT%H%M%S"
    body = "\r\n".join([
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//TABLE//Booking//RU", "BEGIN:VEVENT",
        f"UID:table-{reservation['id']}@table.local", f"DTSTAMP:{datetime.now().strftime(fmt)}",
        f"DTSTART:{start.strftime(fmt)}", f"DTEND:{end.strftime(fmt)}",
        f"SUMMARY:Ужин в TABLE · стол №{reservation['table_number']}",
        f"DESCRIPTION:Бронь №{reservation['id']}\\, гостей: {reservation['guests']}. Стол закреплён на 2 часа.",
        "BEGIN:VALARM", "TRIGGER:-PT2H", "ACTION:DISPLAY", "DESCRIPTION:Через 2 часа ужин в TABLE", "END:VALARM",
        "END:VEVENT", "END:VCALENDAR", ""])
    return Response(body, mimetype="text/calendar",
                    headers={"Content-Disposition": f"attachment; filename=table-booking-{reservation['id']}.ics"})


# ---------------------------------------------------------------------------
# Обзор свободных столов по времени дня (для «умного» выбора времени)
# ---------------------------------------------------------------------------
@bp.get("/api/day-overview")
def day_overview():
    date = request.args.get("date", "")
    try:
        guests = int(request.args.get("guests", "2"))
        day = datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        return jsonify(success=False, message="Укажите дату и число гостей."), 400
    if not 1 <= guests <= 6:
        return jsonify(success=False, message="Гостей: от 1 до 6."), 400
    current = datetime.now()
    slots = []
    for slot in H["open_slots"]:
        moment = datetime.strptime(f"{date} {slot}", "%Y-%m-%d %H:%M")
        if moment <= current:
            slots.append({"time": slot, "free": 0, "past": True})
            continue
        slots.append({"time": slot, "free": H["find_free_count"](date, slot, guests), "past": False})
    suitable = sum(1 for cap in H["tables"].values() if cap >= guests)
    best = sorted([s for s in slots if not s["past"] and s["free"]], key=lambda s: -s["free"])[:3]
    return jsonify(success=True, date=day.strftime("%Y-%m-%d"), guests=guests, suitable=suitable, slots=slots,
                   best=[b["time"] for b in best])
