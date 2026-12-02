"""Помощник посетителя TABLE (RU / KK / EN).

Устройство (см. docs/adr/0002-ai-assistant.md):
1. Правила понимают намерение и вытаскивают из свободного текста дату, время,
   число гостей, зону, имя и телефон («завтра в 7 вечера на четверых на террасе»).
2. Все факты (свободные столы, меню, цены, статус брони) берутся только из
   функций приложения, переданных в ``ctx``. Модель ничего не считает сама.
3. Языковая модель (Ollama локально или OpenAI-совместимый API) подключается
   по желанию и только для вопросов, которые правила не распознали. Если она
   недоступна, помощник отвечает справкой и предлагает подсказки-кнопки.
4. Отменить бронь помощник не может намеренно: отмена требует номера брони и
   телефона и выполняется в «Моя бронь» или в личном кабинете.
"""
from __future__ import annotations

import json
import os
import re
from datetime import date as date_cls, datetime, timedelta
from urllib.request import Request, urlopen

from menu_i18n import CATEGORY_TRANSLATIONS, DESCRIPTION_TRANSLATIONS, MENU_TRANSLATIONS

LANGS = ("ru", "kk", "en")
OPEN_SLOTS = [f"{h:02d}:{m:02d}" for h in range(12, 23) for m in (0, 30) if (h, m) <= (22, 0)]
DEPOSIT = 5000
MAX_GUESTS = 6

# ---------------------------------------------------------------------------
# Тексты
# ---------------------------------------------------------------------------
T = {
    "greeting": {
        "ru": "Здравствуйте! Я помощник TABLE. Могу подобрать и забронировать столик, проверить свободное время, подсказать по меню и депозиту. Напишите, например: «столик завтра в 19:00 на четверых».",
        "kk": "Сәлеметсіз бе! Мен TABLE көмекшісімін. Үстел таңдап, брондай аламын, бос уақытты тексеремін, мәзір мен депозит туралы айтамын. Мысалы: «ертең 19:00-ге төрт адамға үстел».",
        "en": "Hi! I'm the TABLE assistant. I can find and book a table, check free times, and help with the menu and deposit. Try: “a table tomorrow at 7 pm for four”.",
    },
    "ask_date": {"ru": "На какую дату? Можно написать «сегодня», «завтра», «в пятницу» или «5 декабря».",
                 "kk": "Қай күнге? «Бүгін», «ертең», «жұмада» немесе «5 желтоқсан» деп жазуға болады.",
                 "en": "For which date? You can say “today”, “tomorrow”, “Friday” or “5 December”."},
    "ask_time": {"ru": "На какое время? Мы принимаем брони с 12:00 до 22:00 каждые 30 минут.",
                 "kk": "Қай уақытқа? Брондау 12:00-ден 22:00-ге дейін, әр 30 минут сайын.",
                 "en": "What time? We take bookings from 12:00 to 22:00 every 30 minutes."},
    "ask_guests": {"ru": "Сколько будет гостей (от 1 до 6)?", "kk": "Қанша қонақ болады (1-ден 6-ға дейін)?",
                   "en": "How many guests (1 to 6)?"},
    "ask_name": {"ru": "На чьё имя оформить бронь?", "kk": "Брондауды кімнің атына рәсімдейік?",
                 "en": "What name should the booking be under?"},
    "ask_phone": {"ru": "Укажите номер телефона для связи, например +7 707 123 45 67.",
                  "kk": "Байланыс телефонын жазыңыз, мысалы +7 707 123 45 67.",
                  "en": "Please share a contact phone number, e.g. +7 707 123 45 67."},
    "bad_date": {"ru": "Не получилось понять дату или она уже прошла. ", "kk": "Күнді түсіне алмадым немесе ол өтіп кетті. ",
                 "en": "I couldn't read that date, or it is in the past. "},
    "bad_time": {"ru": "Такое время не подходит: брони принимаются с 12:00 до 22:00 с шагом 30 минут. ",
                 "kk": "Бұл уақыт келмейді: брондау 12:00–22:00, 30 минут қадаммен. ",
                 "en": "That time doesn't work: bookings are 12:00–22:00 in 30-minute steps. "},
    "bad_guests": {"ru": "Онлайн можно забронировать стол на 1–6 гостей. Для большой компании позвоните администратору. ",
                   "kk": "Онлайн 1–6 қонаққа үстел брондауға болады. Үлкен топ үшін әкімшіге хабарласыңыз. ",
                   "en": "Online bookings are for 1–6 guests. For a larger group, please call the restaurant. "},
    "bad_phone": {"ru": "Номер выглядит неполным. ", "kk": "Нөмір толық емес сияқты. ", "en": "That number looks incomplete. "},
    "bad_name": {"ru": "Имя должно быть от 2 до 50 символов. ", "kk": "Аты 2–50 таңба болуы керек. ",
                 "en": "The name should be 2–50 characters. "},
    "free": {"ru": "{date} в {time} для {gw} есть свободный стол №{table} ({zone}).",
             "kk": "{date}, {time}: {guests} қонаққа №{table} бос үстел бар ({zone}).",
             "en": "On {date} at {time} table #{table} ({zone}) is free for {guests}."},
    "not_free": {"ru": "{date} в {time} для {gw} свободных столов нет.",
                 "kk": "{date}, {time}: {guests} қонаққа бос үстел жоқ.",
                 "en": "No free tables on {date} at {time} for {guests}."},
    "alternatives": {"ru": " Ближайшее свободное время: {times}.", "kk": " Жақын бос уақыт: {times}.",
                     "en": " Nearest free times: {times}."},
    "no_alternatives": {"ru": " В этот день мест уже нет, попробуйте другую дату.",
                        "kk": " Бұл күні орын жоқ, басқа күнді таңдаңыз.",
                        "en": " That day is fully booked, please try another date."},
    "zone_fallback": {"ru": " На террасе мест нет, предлагаю стол в зале.", "kk": " Террасада орын жоқ, залдан ұсынамын.",
                      "en": " The terrace is full, so I suggest a table indoors."},
    "deposit_note": {"ru": " Для этой брони нужен депозит {amount} ₸ (демо-оплата, 15 минут на оплату).",
                     "kk": " Бұл брондауға {amount} ₸ депозит қажет (демо-төлем, төлеуге 15 минут).",
                     "en": " This booking needs a {amount} ₸ deposit (demo payment, 15 minutes to pay)."},
    "confirm": {"ru": "Проверьте: {date}, {time}, гостей: {guests}, стол №{table} ({zone}), имя: {name}, телефон: {phone}.{deposit} Оформляю?",
                "kk": "Тексеріңіз: {date}, {time}, қонақ: {guests}, №{table} үстел ({zone}), аты: {name}, телефон: {phone}.{deposit} Рәсімдейін бе?",
                "en": "Please check: {date}, {time}, guests: {guests}, table #{table} ({zone}), name: {name}, phone: {phone}.{deposit} Shall I book it?"},
    "booked": {"ru": "Готово! Бронь №{id} подтверждена: стол №{table}, {date} в {time}. Сохраните номер брони.",
               "kk": "Дайын! №{id} брондау расталды: №{table} үстел, {date}, {time}. Брондау нөмірін сақтаңыз.",
               "en": "Done! Booking #{id} is confirmed: table #{table}, {date} at {time}. Please keep the booking number."},
    "booked_pay": {"ru": "Бронь №{id} создана и ждёт демо-депозит {amount} ₸. Она подтвердится после оплаты; на оплату 15 минут.",
                   "kk": "№{id} брондау жасалды, {amount} ₸ демо-депозитті күтуде. Төлемнен кейін расталады; төлеуге 15 минут.",
                   "en": "Booking #{id} is created and awaits the {amount} ₸ demo deposit. It is confirmed after payment; you have 15 minutes."},
    "booking_failed": {"ru": "Не получилось оформить бронь: {reason}", "kk": "Брондау рәсімделмеді: {reason}",
                       "en": "Could not complete the booking: {reason}"},
    "stopped": {"ru": "Хорошо, оформление остановлено. Если передумаете — просто напишите дату и время.",
                "kk": "Жарайды, рәсімдеу тоқтатылды. Ойыңыз өзгерсе, күн мен уақытты жазыңыз.",
                "en": "OK, I've stopped the booking. Just send a date and time whenever you're ready."},
    "resume": {"ru": "\n\nПродолжим бронь? ", "kk": "\n\nБрондауды жалғастырамыз ба? ", "en": "\n\nShall we continue the booking? "},
    "book_offer": {"ru": " Забронировать?", "kk": " Брондайын ба?", "en": " Shall I book it?"},
    "cancel_info": {"ru": "Отменить бронь можно в личном кабинете или через «Моя бронь» вверху страницы — понадобятся номер брони и телефон. Я сам бронь не отменяю, чтобы её не отменил посторонний. Если депозит был оплачен, в демо-режиме отмечается возврат.",
                    "kk": "Брондаудан жеке кабинетте немесе беттің жоғарғы жағындағы «Менің брондауым» арқылы бас тартуға болады — брондау нөмірі мен телефон керек. Бөгде адам бас тартпауы үшін мен мұны өзім жасамаймын.",
                    "en": "You can cancel in your account or via “My booking” at the top of the page using the booking number and phone. I don't cancel bookings myself so that nobody else can cancel yours."},
    "payment_info": {"ru": "Депозит {amount} ₸ нужен, если гостей больше 4, есть предзаказ блюд или выбран стол заметно больше компании (1–2 гостя за столом на 4–6, 4 гостя за столом на 6). Оплата демонстрационная: деньги не списываются. На оплату даётся 15 минут, иначе бронь освобождается. При отмене оплаченной брони отмечается возврат.",
                     "kk": "{amount} ₸ депозит 4-тен көп қонақ болса, тағам алдын ала тапсырылса немесе компаниядан едәуір үлкен үстел таңдалса қажет. Төлем демонстрациялық: ақша алынбайды. Төлеуге 15 минут беріледі.",
                     "en": "A {amount} ₸ deposit is needed for more than 4 guests, a food pre-order, or a table much larger than the party. Payment is a demo: no money is charged. You have 15 minutes to pay, otherwise the table is released."},
    "hours_info": {"ru": "Мы открыты ежедневно с 12:00 до 23:00. Онлайн-бронь — с 12:00 до 22:00, стол закрепляется на 2 часа. Бронировать можно минимум за 15 минут до визита.",
                   "kk": "Күн сайын 12:00-ден 23:00-ге дейін жұмыс істейміз. Онлайн брондау 12:00–22:00, үстел 2 сағатқа беріледі.",
                   "en": "We're open daily 12:00–23:00. Online bookings are 12:00–22:00 and a table is held for 2 hours."},
    "tables_info": {"ru": "В зале 10 столиков, на террасе 6 — всего 16, на 2, 4 и 6 гостей. В пожеланиях к брони можно выбрать место у окна, тихое место, детский стул или доступный стол.",
                    "kk": "Залда 10 үстел, террасада 6 үстел бар — барлығы 16; 2, 4 және 6 адамдық. Тілектерде терезе жаны, тыныш орын, балалар орындығын таңдауға болады.",
                    "en": "There are 10 tables indoors and 6 on the terrace (16 in total), for 2, 4 or 6 guests. In the booking wishes you can ask for a window seat, a quiet spot, a high chair or an accessible table."},
    "contacts_info": {"ru": "Адрес: {address}. Телефон: {phone}.", "kk": "Мекенжай: {address}. Телефон: {phone}.",
                      "en": "Address: {address}. Phone: {phone}."},
    "thanks": {"ru": "Пожалуйста! Хорошего вечера в TABLE.", "kk": "Оқасы жоқ! TABLE-да кешіңіз жақсы өтсін.",
               "en": "You're welcome! Enjoy your evening at TABLE."},
    "fallback": {"ru": "Я пока не понял вопрос. Я умею: бронировать стол, проверять свободное время, рассказывать о меню, депозите, отмене и часах работы.",
                 "kk": "Сұрақты түсінбедім. Мен үстел брондаймын, бос уақытты тексеремін, мәзір, депозит, бас тарту және жұмыс уақыты туралы айтамын.",
                 "en": "I didn't quite get that. I can book a table, check free times, and tell you about the menu, deposit, cancellation and opening hours."},
    "menu_intro": {"ru": "Из меню{filter}:", "kk": "Мәзірден{filter}:", "en": "From the menu{filter}:"},
    "menu_empty": {"ru": "По такому запросу в меню ничего не нашлось. Спросите про закуски, салаты, супы, горячее, пасту, десерты или напитки.",
                   "kk": "Мұндай тағам мәзірде табылмады. Тіскебасар, салат, сорпа, ыстық тағам, паста, десерт не сусын туралы сұраңыз.",
                   "en": "Nothing in the menu matches that. Ask about starters, salads, soups, mains, pasta, desserts or drinks."},
    "menu_more": {"ru": "\nПредзаказ блюд можно добавить в форме бронирования.", "kk": "\nТағамды алдын ала брондау формасында қосуға болады.",
                  "en": "\nYou can pre-order dishes in the booking form."},
    "recommend_intro": {"ru": "Гости чаще всего хвалят:", "kk": "Қонақтар жиі мақтайтыны:", "en": "Guest favourites:"},
    "lookup_need": {"ru": "Чтобы показать бронь, напишите её номер и телефон, например: «бронь 12, +77071234567».",
                    "kk": "Брондауды көрсету үшін нөмірі мен телефонын жазыңыз, мысалы: «брондау 12, +77071234567».",
                    "en": "To show a booking, send its number and phone, e.g. “booking 12, +77071234567”."},
    "lookup_ok": {"ru": "Бронь №{id}: {date} в {time}, стол №{table}, гостей: {guests}. Статус: {status}.",
                  "kk": "№{id} брондау: {date}, {time}, №{table} үстел, қонақ: {guests}. Мәртебесі: {status}.",
                  "en": "Booking #{id}: {date} at {time}, table #{table}, guests: {guests}. Status: {status}."},
    "lookup_fail": {"ru": "Бронь с таким номером и телефоном не найдена.", "kk": "Мұндай нөмір мен телефонмен брондау табылмады.",
                    "en": "No booking found for that number and phone."},
    "ai_note": {"ru": "", "kk": "", "en": ""},
}

CHIPS = {
    "start": {"ru": ["Столик на сегодня", "Столик на завтра в 19:00", "Что посоветуете?", "Нужен ли депозит?"],
              "kk": ["Бүгінге үстел", "Ертең 19:00-ге үстел", "Не ұсынасыз?", "Депозит керек пе?"],
              "en": ["A table for today", "Tomorrow at 7 pm", "What do you recommend?", "Do I need a deposit?"]},
    "yesno": {"ru": ["Да, оформить", "Изменить время", "Отмена"], "kk": ["Иә, рәсімде", "Уақытты өзгерту", "Бас тарту"],
              "en": ["Yes, book it", "Change time", "Cancel"]},
    "guests": {"ru": ["2", "3", "4", "6"], "kk": ["2", "3", "4", "6"], "en": ["2", "3", "4", "6"]},
    "date": {"ru": ["Сегодня", "Завтра", "В пятницу"], "kk": ["Бүгін", "Ертең", "Жұмада"], "en": ["Today", "Tomorrow", "Friday"]},
    "time": {"ru": ["18:00", "19:00", "20:00"], "kk": ["18:00", "19:00", "20:00"], "en": ["18:00", "19:00", "20:00"]},
}

STATUS_NAMES = {
    "confirmed": ("подтверждена", "расталды", "confirmed"),
    "pending_payment": ("ожидает депозит", "депозитті күтуде", "awaiting deposit"),
    "arrived": ("гость пришёл", "қонақ келді", "guest arrived"),
    "completed": ("завершена", "аяқталды", "completed"),
    "cancelled": ("отменена", "бас тартылды", "cancelled"),
}
ZONE_NAMES = {"hall": ("зал", "зал", "indoors"), "terrace": ("терраса", "терраса", "terrace")}


def guests_word(n: int) -> str:
    if n % 10 == 1 and n % 100 != 11:
        return f"{n} гостя"
    return f"{n} гостей"


def t(key: str, lang: str, **values) -> str:
    text = T[key][lang]
    return text.format(**values) if values else text


def li(lang: str) -> int:
    return LANGS.index(lang)


# ---------------------------------------------------------------------------
# Язык и намерения
# ---------------------------------------------------------------------------
def detect_language(text: str) -> str:
    low = text.lower()
    if any(ch in low for ch in "әіңғүұқөһ") or re.search(r"\b(сәлем|рахмет|ертең|бүгін|үстел|қанша|бар ма)\b", low):
        return "kk"
    if not re.search(r"[а-яё]", low) and re.search(r"[a-z]", low):
        return "en"
    return "ru"


INTENT_KEYWORDS = {
    "cancel": [r"отмен", r"cancel", r"бас тарт", r"болдырма", r"перенест", r"reschedul", r"ауыстыр"],
    "my_booking": [r"мо[яю] брон", r"моей брон", r"статус брон", r"my booking", r"my reservation", r"booking status",
                   r"менің брон", r"брон\w* (№|номер|#)?\s*\d+", r"booking #?\d+"],
    "payment": [r"депозит", r"предоплат", r"оплат", r"deposit", r"prepay", r"\bpay", r"төле", r"kaspi", r"карт"],
    "recommend": [r"посовет", r"рекоменд", r"что вкусн", r"фирменн", r"\bхит", r"recommend", r"suggest", r"best dish",
                  r"popular", r"ұсын", r"не жеймін", r"дәмді"],
    "menu": [r"меню", r"блюд", r"\bеда", r"поесть", r"цен[аы]", r"стоит", r"сколько стоит", r"menu", r"dish", r"food",
             r"price", r"мәзір", r"тағам", r"баға", r"салат", r"суп", r"паст", r"десерт", r"напит", r"кофе", r"закуск",
             r"вегетариан", r"vegetarian", r"vegan", r"рыб", r"fish", r"dessert", r"drink", r"сусын", r"горяч", r"сорпа"],
    "hours": [r"час[ыа]? работ", r"во сколько (вы )?(открыва|закрыва)", r"закрываете", r"открываете", r"до скольки", r"режим", r"open", r"close", r"hours",
              r"жұмыс уақыт", r"нешеде", r"работает"],
    "contacts": [r"адрес", r"где наход", r"как добрат", r"телефон ресторан", r"контакт", r"address", r"where are",
                 r"location", r"мекенжай", r"қайда", r"парков", r"parking"],
    "tables": [r"сколько стол", r"қанша үстел", r"how many tables", r"террас", r"terrace", r"\bзал", r"\bhall", r"indoor", r"у окна", r"window", r"сколько стол",
               r"какие стол", r"детск", r"high chair", r"тихое", r"quiet", r"доступн", r"accessib", r"инвалид"],
    "availability": [r"свобод", r"есть ли (стол|мест)", r"есть (стол|мест)", r"занят", r"available", r"free table",
                     r"any table", r"бос", r"орын бар"],
    "booking": [r"заброн", r"брониров", r"\bбронь", r"столик на", r"стол на", r"зарезерв", r"запиш", r"\bbook",
                r"reserv", r"table for", r"брондау", r"брондай", r"үстел\w* (керек|алу|брон)", r"хочу стол", r"нужен стол",
                r"бронь\w*"],
    "thanks": [r"спасибо", r"благодар", r"thank", r"рахмет", r"\bthx"],
    "greeting": [r"^(привет\w*|здравств\w*|добр\w+ (день|вечер|утро)|салам\w*|hello|hi|hey|сәлем\w*|қайырлы)\b"],
}
INTENT_PRIORITY = ["cancel", "my_booking", "payment", "recommend", "availability", "booking", "menu", "hours",
                   "contacts", "tables", "thanks", "greeting"]
TABLES_QUESTION = r"сколько (у вас )?стол|қанша үстел|how many tables"


def classify_intent(text: str) -> str:
    """Классификатор на правилах — базовое решение без ИИ (ЛЗ 12)."""
    low = text.lower().strip()
    hits = {name: sum(1 for p in pats if re.search(p, low)) for name, pats in INTENT_KEYWORDS.items()}
    if re.search(TABLES_QUESTION, low):
        return "tables"
    slots = extract_slots(text, datetime.now())
    # «завтра в 19 на 4» без глаголов — это тоже запрос брони
    if not any(hits.values()) and sum(k in slots for k in ("date", "time", "guests")) >= 2:
        return "booking"
    booking_slots = sum(k in slots for k in ("date", "time", "guests"))
    if booking_slots >= 2 and not any(hits[k] for k in ("cancel", "my_booking", "payment", "recommend")):
        return "availability" if hits["availability"] else "booking"
    for name in INTENT_PRIORITY:
        if hits[name]:
            if name in ("booking", "tables") and hits.get("availability"):
                return "availability"
            if name == "menu" and hits.get("booking") and ("date" in slots or "time" in slots):
                return "booking"
            return name
    return "other"


# ---------------------------------------------------------------------------
# Извлечение параметров брони из свободного текста
# ---------------------------------------------------------------------------
MONTHS = {
    1: ["январ", "jan", "қаңтар"], 2: ["феврал", "feb", "ақпан"], 3: ["март", "mar", "наурыз"],
    4: ["апрел", "apr", "сәуір"], 5: ["мая", "май", "may", "мамыр"], 6: ["июн", "jun", "маусым"],
    7: ["июл", "jul", "шілде"], 8: ["август", "aug", "тамыз"], 9: ["сентябр", "sep", "қыркүйек"],
    10: ["октябр", "oct", "қазан"], 11: ["ноябр", "nov", "қараша"], 12: ["декабр", "dec", "желтоқсан"],
}
WEEKDAYS = [
    ["понедельник", "monday", "дүйсенбі"], ["вторник", "tuesday", "сейсенбі"], ["сред", "wednesday", "сәрсенбі"],
    ["четверг", "thursday", "бейсенбі"], ["пятниц", "friday", "жұма"], ["суббот", "saturday", "сенбі"],
    ["воскресен", "sunday", "жексенбі"],
]
NUMBER_WORDS = {
    1: ["один", "одна", "одного", "одному", "one", "бір", "alone", "сам", "одн"],
    2: ["два", "двое", "двоих", "вдвоём", "вдвоем", "two", "екі", "couple", "пара"],
    3: ["три", "трое", "троих", "втроём", "втроем", "three", "үш"],
    4: ["четыре", "четверо", "четверых", "вчетвером", "four", "төрт"],
    5: ["пять", "пятеро", "пятерых", "впятером", "five", "бес"],
    6: ["шесть", "шестеро", "шестерых", "вшестером", "six", "алты"],
    7: ["семь", "семеро", "seven", "жеті"], 8: ["восемь", "eight", "сегіз"], 10: ["десять", "ten", "он"],
}
PEOPLE = r"(?:человек|чел\.?|персон\w*|гост\w*|people|persons?|guests?|pax|адам\w*|кісі\w*|қонақ\w*)"


def _number_from_word(word: str):
    for value, words in NUMBER_WORDS.items():
        if word in words:
            return value
    return None


def parse_date(text: str, now: datetime):
    low = text.lower()
    today = now.date()
    if re.search(r"послезавтра|day after tomorrow|арғы күні|бүрсігүні", low):
        return today + timedelta(days=2)
    if re.search(r"завтра|tomorrow|ертең", low):
        return today + timedelta(days=1)
    if re.search(r"сегодня|today|tonight|бүгін", low):
        return today
    m = re.search(r"\b(20\d\d)-(\d{1,2})-(\d{1,2})\b", low)
    if m:
        try:
            return date_cls(int(m[1]), int(m[2]), int(m[3]))
        except ValueError:
            return None
    m = None
    for cand in re.finditer(r"\b(\d{1,2})[./](\d{1,2})(?:[./](\d{2,4}))?\b", low):
        before = low[:cand.start()].split()
        if cand[3] or not before or before[-1] not in ("в", "к", "at", "сағат"):
            m = cand
            break
    if m and int(m[2]) <= 12 and not re.search(rf"{re.escape(m[0])}\s*(?:{PEOPLE})", low):
        year = int(m[3]) if m[3] else today.year
        year = year + 2000 if year < 100 else year
        try:
            result = date_cls(year, int(m[2]), int(m[1]))
        except ValueError:
            return None
        if not m[3] and result < today:
            result = result.replace(year=year + 1)
        return result
    for month, stems in MONTHS.items():
        for stem in stems:
            m = re.search(rf"\b(\d{{1,2}})\s*(?:-?ші|-?шы|th|st|nd|rd)?\s*{stem}\w*", low) or \
                re.search(rf"\b{stem}\w*\s+(\d{{1,2}})\b", low)
            if m:
                try:
                    result = date_cls(today.year, month, int(m[1]))
                except ValueError:
                    return None
                return result if result >= today else result.replace(year=today.year + 1)
    for index, stems in enumerate(WEEKDAYS):
        if any(re.search(rf"\b{s}", low) for s in stems):
            delta = (index - today.weekday()) % 7
            if delta == 0 and now.hour >= 22:
                delta = 7
            if re.search(r"следующ|next|келесі", low) and delta < 7:
                delta += 7 if delta == 0 else 0
            return today + timedelta(days=delta)
    return None


def parse_time(text: str):
    low = text.lower()
    m = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", low) or \
        re.search(r"(?:\bв|\bк|\bat|\bсағат)\s+([01]?\d|2[0-3])\.([0-5]\d)\b(?!\.\d)", low)
    if m:
        hour, minute = int(m[1]), int(m[2])
        if re.search(r"\b(pm|вечера|кешкі)\b", low) and hour < 12:
            hour += 12
        return f"{hour:02d}:{minute:02d}"
    m = re.search(r"\b(\d{1,2})\s*(am|pm|p\.m\.|a\.m\.)", low)
    if m:
        hour = int(m[1]) % 12 + (12 if m[2].startswith("p") else 0)
        return f"{hour:02d}:00"
    m = re.search(r"(?:\bв|\bк|\bна|\bat|\baround|\bсағат|\bс)\s+(\d{1,2})(?:\s*(?:час\w*|ч\b|o'?clock))?(?:\s*(утра|дня|вечера|ночи|кешкі|түскі))?(?!\s*(?:\d|" + PEOPLE + r"|[./-]))", low)
    if not m:
        m = re.search(r"\b(\d{1,2})\s*(?:-?(?:да|де|та|те)\b|час\w*)(?:\s*(утра|дня|вечера))?", low)
    if m:
        hour = int(m[1])
        part = m[2] if m.lastindex and m.lastindex >= 2 else None
        if hour > 23:
            return None
        if (part in ("вечера", "дня", "кешкі", "түскі") or (part is None and 1 <= hour <= 10)) and hour < 12:
            hour += 12
        return f"{hour:02d}:00"
    if re.search(r"\bв полдень\b|\bnoon\b|\bтүс\b", low):
        return "12:00"
    return None


def parse_guests(text: str):
    low = text.lower()
    m = re.search(rf"\b(\d{{1,2}})\s*-?\s*{PEOPLE}", low) or \
        re.search(r"\b(?:на|for|party of|нас|we are|table for)\s+(\d{1,2})\b(?!\s*[:.]\d)(?!\s*(?:час|ч\b|pm|am|вечера|утра|дня|декабр|январ|феврал|март|апрел|ма[яй]|июн|июл|август|сентябр|октябр|ноябр))", low)
    if m:
        return int(m[1])
    for word in re.findall(r"[a-zа-яёәіңғүұқөһ]+", low):
        value = _number_from_word(word)
        if value and re.search(rf"\b{word}\b(\s*{PEOPLE})?", low):
            if word in ("бір", "он", "сам", "одн", "пара") and not re.search(rf"\b{word}\s*{PEOPLE}", low):
                continue
            if word in ("one", "two", "three", "four", "five", "six") and not re.search(rf"(for|of|we are)\s+{word}|{word}\s*{PEOPLE}", low):
                continue
            return value
    return None


def parse_phone(text: str):
    digits_source = re.search(r"(\+?\d[\d\s()\-]{9,18}\d)", text)
    if not digits_source:
        return None
    digits = re.sub(r"\D", "", digits_source[1])
    if len(digits) == 11 and digits[0] in "78":
        return "+7" + digits[1:]
    if len(digits) == 10 and digits[0] == "7":
        return "+7" + digits
    return None


def parse_name(text: str):
    m = re.search(r"(?:меня зовут|моё имя|мое имя|my name is|i am|i'm|на имя|атым|менің атым)\s+([A-Za-zА-Яа-яЁёӘәІіҢңҒғҮүҰұҚқӨөҺһ\- ]{2,50})", text, re.I)
    if m:
        return m[1].strip().split("  ")[0].strip(" ,.").title()
    return None


def parse_zone(text: str):
    low = text.lower()
    if re.search(r"террас|terrace|outside|outdoor|на улице|далада", low):
        return "terrace"
    if re.search(r"\bв зале|\bзал\b|indoor|inside|ішінде", low):
        return "hall"
    return None


def extract_slots(text: str, now: datetime) -> dict:
    slots = {}
    phone = parse_phone(text)
    cleaned = text.replace(phone_raw(text), " ") if phone else text
    d = parse_date(cleaned, now)
    if d:
        slots["date"] = d.isoformat()
    tm = parse_time(cleaned)
    if tm:
        slots["time"] = tm
    g = parse_guests(cleaned)
    if g:
        slots["guests"] = g
    z = parse_zone(cleaned)
    if z:
        slots["zone"] = z
    n = parse_name(cleaned)
    if n:
        slots["name"] = n
    if phone:
        slots["phone"] = phone
    return slots


def phone_raw(text: str) -> str:
    m = re.search(r"(\+?\d[\d\s()\-]{9,18}\d)", text)
    return m[1] if m else ""


# ---------------------------------------------------------------------------
# Меню
# ---------------------------------------------------------------------------
def localize_menu_item(item, language):
    if language == "ru":
        return dict(item)
    index = 0 if language == "kk" else 1
    localized = dict(item)
    localized["name"] = MENU_TRANSLATIONS.get(item.get("name"), (item.get("name"),) * 2)[index]
    localized["category"] = CATEGORY_TRANSLATIONS.get(item.get("category"), (item.get("category"),) * 2)[index]
    description = item.get("description")
    if description:
        localized["description"] = DESCRIPTION_TRANSLATIONS.get(description, (description,) * 2)[index]
    return localized


CATEGORY_WORDS = {
    "Закуски": [r"закуск", r"starter", r"appetizer", r"тіскебасар", r"снек"],
    "Салаты": [r"салат", r"salad"],
    "Супы": [r"суп", r"soup", r"сорпа", r"көже"],
    "Горячие блюда": [r"горяч", r"основн", r"main", r"hot dish", r"ыстық", r"мяс", r"meat", r"ет\b"],
    "Паста": [r"паст", r"pasta", r"спагетти", r"феттучини"],
    "Десерты": [r"десерт", r"сладк", r"dessert", r"sweet", r"тәтті", r"торт", r"cake"],
    "Напитки": [r"напит", r"пить", r"drink", r"кофе", r"coffee", r"сусын", r"лимонад", r"сок\b", r"juice"],
}
MEAT_FISH = r"говяд|ростбиф|курин|куриц|бекон|лосос|кревет|утин|телят|тартар|щёч|щеч|филе"
RECOMMENDED = ["Томлёные говяжьи щёчки", "Паста с креветками", "Салат с лососем", "Баскский чизкейк", "Домашний лимонад"]


def filter_menu(text: str, menu: list) -> tuple[list, str]:
    low = text.lower()
    items = list(menu)
    labels = []
    cats = [cat for cat, pats in CATEGORY_WORDS.items() if any(re.search(p, low) for p in pats)]
    if cats:
        items = [i for i in items if i.get("category") in cats]
        labels.extend(cats)
    if re.search(r"вегетар|без мяса|vegetarian|vegan|meat-free|етсіз", low):
        items = [i for i in items if not re.search(MEAT_FISH, (i.get("name", "") + " " + (i.get("description") or "")).lower())]
        labels.append("veg")
    if re.search(r"рыб|морепрод|fish|seafood|балық", low):
        items = [i for i in items if re.search(r"лосос|кревет", (i.get("name", "") + " " + (i.get("description") or "")).lower())]
        labels.append("fish")
    m = re.search(r"(?:до|дешевле|не дороже|under|below|less than|cheaper than|дейін|арзан)\s*(\d[\d\s]{2,6})", low) or \
        re.search(r"(\d[\d\s]{2,6})\s*(?:₸|тг|тенге|kzt)?\s*(?:дейін|-ға дейін)", low)
    if m:
        limit = int(re.sub(r"\D", "", m[1]))
        items = [i for i in items if int(i.get("price", 0)) <= limit]
        labels.append(f"≤{limit}")
    if re.search(r"дешев|недорог|cheap|budget|арзан", low) and not m:
        items = sorted(items, key=lambda i: i.get("price", 0))[:6]
    return items, ", ".join(labels)


def format_menu(items: list, lang: str, limit: int = 8) -> str:
    lines = []
    for item in items[:limit]:
        loc = localize_menu_item(item, lang)
        lines.append(f"• {loc['name']} — {int(item['price']):,} ₸".replace(",", " "))
    if len(items) > limit:
        lines.append({"ru": f"…и ещё {len(items) - limit}", "kk": f"…тағы {len(items) - limit}",
                      "en": f"…and {len(items) - limit} more"}[lang])
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Языковая модель (необязательно)
# ---------------------------------------------------------------------------
SYSTEM_PROMPTS = {
    "ru": ("Ты помощник ресторана TABLE. Отвечай кратко (до 3 предложений) только на русском. Используй только факты "
           "из блока ФАКТЫ. Не придумывай блюда, цены, адреса, акции и свободные столы. Не утверждай, что бронь создана "
           "или отменена. Если ответа нет в фактах — скажи, что уточнить можно у администратора. Не проси пароли и данные карт."),
    "kk": ("Сен TABLE мейрамханасының көмекшісісің. Тек қазақ тілінде қысқа жауап бер (3 сөйлемге дейін). Тек ФАКТІЛЕР "
           "блогындағы деректерді қолдан. Тағам, баға, бос үстел ойдан шығарма. Брондау жасалды не жойылды деп айтпа."),
    "en": ("You are the TABLE restaurant assistant. Reply briefly (max 3 sentences) in English only. Use only the FACTS "
           "block. Never invent dishes, prices, addresses, promotions or free tables. Never claim a booking was made or "
           "cancelled. If the facts do not answer, suggest asking the restaurant staff. Never ask for passwords or card data."),
}


def facts_block(menu: list, lang: str) -> str:
    info = restaurant_info()
    lines = [t("hours_info", lang), t("tables_info", lang), t("payment_info", lang, amount=DEPOSIT),
             t("contacts_info", lang, **info)]
    lines.append("MENU: " + json.dumps([{k: localize_menu_item(i, lang).get(k) for k in ("name", "category", "price")}
                                         for i in menu[:40]], ensure_ascii=False))
    return "\n".join(lines)


def call_llm(question: str, menu: list, lang: str):
    """Ollama (OLLAMA_MODEL) или OpenAI-совместимый API (OPENAI_API_KEY). None — если не настроено/ошибка."""
    system = SYSTEM_PROMPTS[lang] + "\n\nФАКТЫ / FACTS:\n" + facts_block(menu, lang)
    timeout = float(os.environ.get("LLM_TIMEOUT", "12"))
    try:
        if os.environ.get("OLLAMA_MODEL"):
            url = os.environ.get("OLLAMA_URL", "http://localhost:11434").rstrip("/") + "/api/chat"
            body = {"model": os.environ["OLLAMA_MODEL"], "stream": False,
                    "options": {"temperature": 0, "seed": 42, "num_predict": 200},
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": question}]}
            req = Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
            with urlopen(req, timeout=timeout) as resp:
                text = json.load(resp)["message"]["content"].strip()
            return text or None
        key = os.environ.get("OPENAI_API_KEY", "").strip()
        if key:
            url = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/") + "/chat/completions"
            body = {"model": os.environ.get("OPENAI_MODEL", "gpt-4o-mini"), "temperature": 0, "max_tokens": 250,
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": question}]}
            req = Request(url, data=json.dumps(body).encode(),
                          headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
            with urlopen(req, timeout=timeout) as resp:
                text = json.load(resp)["choices"][0]["message"]["content"].strip()
            return text or None
    except Exception:  # провайдер недоступен — работаем по правилам
        return None
    return None


def llm_configured() -> bool:
    return bool(os.environ.get("OLLAMA_MODEL") or os.environ.get("OPENAI_API_KEY", "").strip())


def restaurant_info() -> dict:
    return {"address": os.environ.get("RESTAURANT_ADDRESS", "уточняйте у администратора"),
            "phone": os.environ.get("RESTAURANT_PHONE", "указан на странице брони после оформления")}


# ---------------------------------------------------------------------------
# Диалог
# ---------------------------------------------------------------------------
YES = r"^(да|ага|конечно|оформ|подтвержд|верно|ок|okay|ok|yes|yep|sure|confirm|book it|иә|ия|иа|рәсімде|дұрыс|жарайды)\b"
NO = r"^(нет|не надо|стоп|отмена|отменить|cancel|no|stop|жоқ|бас тарту|тоқтат)\b"


def human_date(iso: str, lang: str) -> str:
    d = date_cls.fromisoformat(iso)
    months = {"ru": ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"],
              "kk": ["қаңтар", "ақпан", "наурыз", "сәуір", "мамыр", "маусым", "шілде", "тамыз", "қыркүйек", "қазан", "қараша", "желтоқсан"],
              "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]}
    if lang == "en":
        return f"{d.day} {months['en'][d.month - 1]}"
    return f"{d.day} {months[lang][d.month - 1]}"


def reply(answer, lang, mode="rules", chips=None, action=None):
    return {"answer": answer, "mode": mode, "chips": chips or [], "action": action, "language": lang}


def validate_slot(name, value, now):
    if name == "date":
        return date_cls.fromisoformat(value) >= now.date()
    if name == "time":
        return value in OPEN_SLOTS
    if name == "guests":
        return 1 <= int(value) <= MAX_GUESTS
    if name == "name":
        return 2 <= len(value) <= 50
    if name == "phone":
        return bool(re.fullmatch(r"\+7\d{10}", value))
    return True


def handle_message(message: str, state: dict | None, ctx: dict) -> tuple[dict, dict]:
    """Главная функция диалога. Возвращает (ответ, новое состояние)."""
    state = dict(state or {})
    now = ctx.get("now") or datetime.now()
    lang = ctx.get("language") if ctx.get("language") in LANGS else detect_language(message)
    text = message.strip()
    low = text.lower()
    menu = ctx.get("menu") or []
    booking = state.get("booking")

    # --- Внутри оформления брони ------------------------------------------
    if booking is not None:
        if re.search(NO, low) and booking.get("awaiting") != "time_change":
            state.pop("booking", None)
            return reply(t("stopped", lang), lang, chips=CHIPS["start"][lang]), state
        if booking.get("awaiting") == "confirm" and re.search(YES, low):
            return finish_booking(booking, state, ctx, lang)
        intent = classify_intent(text)
        if intent in ("menu", "recommend", "payment", "hours", "contacts", "tables", "cancel") and \
                not extract_slots(text, now).keys() & {"date", "time", "guests", "phone"}:
            info, _ = answer_info(intent, text, menu, lang)
            follow, chips = next_question(booking, state, ctx, lang, now)
            return reply(info["answer"] + t("resume", lang) + follow, lang, chips=chips), state
        new = extract_slots(text, now)
        awaiting = booking.get("awaiting")
        if re.search(r"изменить время|change time|уақытты өзгерт", low):
            booking.pop("time", None)
            booking.pop("table", None)
        # прямой ответ на заданный вопрос
        if awaiting == "name" and "name" not in new and not new.keys() & {"date", "time", "guests", "phone"}:
            new["name"] = text.strip(" .,!").title()[:50]
        if awaiting == "guests" and "guests" not in new:
            m = re.fullmatch(r"\s*(\d{1,2})\s*", text)
            word = _number_from_word(low.strip(" .!"))
            if m or word:
                new["guests"] = int(m[1]) if m else word
        if awaiting == "time" and "time" not in new:
            m = re.fullmatch(r"\s*(\d{1,2})\s*", text)
            if m:
                hour = int(m[1])
                new["time"] = f"{hour + 12 if 1 <= hour <= 10 else hour:02d}:00"
        errors = []
        for key, value in new.items():
            if key in ("zone",):
                booking[key] = value
                continue
            if validate_slot(key, value, now):
                if key in ("date", "time", "guests", "zone") and booking.get(key) != value:
                    booking.pop("table", None)
                booking[key] = value
            else:
                errors.append({"date": "bad_date", "time": "bad_time", "guests": "bad_guests",
                               "name": "bad_name", "phone": "bad_phone"}[key])
        if not new and awaiting in ("date", "time", "phone"):
            errors.append({"date": "bad_date", "time": "bad_time", "phone": "bad_phone"}[awaiting])
        prefix = "".join(t(e, lang) for e in errors)
        follow, chips = next_question(booking, state, ctx, lang, now)
        state["booking"] = booking
        return reply(prefix + follow, lang, chips=chips), state

    # --- Новый запрос ------------------------------------------------------
    intent = classify_intent(text)
    slots = extract_slots(text, now)
    if intent in ("booking", "availability"):
        booking = {}
        user = ctx.get("user") or {}
        if user.get("name"):
            booking["name"] = user["name"]
        if user.get("phone"):
            booking["phone"] = user["phone"]
        errors = []
        for key, value in slots.items():
            if validate_slot(key, value, now):
                booking[key] = value
            else:
                errors.append({"date": "bad_date", "time": "bad_time", "guests": "bad_guests",
                               "name": "bad_name", "phone": "bad_phone"}.get(key, "bad_date"))
        state["booking"] = booking
        follow, chips = next_question(booking, state, ctx, lang, now, availability_only=intent == "availability")
        return reply("".join(t(e, lang) for e in errors) + follow, lang, chips=chips), state
    if intent == "my_booking":
        m = re.search(r"(?:№|#|номер|брон\w*|booking|брондау)\s*(\d{1,7})", low)
        phone = slots.get("phone")
        if m and phone and ctx.get("lookup"):
            found = ctx["lookup"](int(m[1]), phone)
            if found:
                status = STATUS_NAMES.get(found["status"], (found["status"],) * 3)[li(lang)]
                return reply(t("lookup_ok", lang, id=found["id"], date=human_date(found["reservation_date"], lang),
                               time=found["reservation_time"], table=found["table_number"], guests=found["guests"],
                               status=status), lang), state
            return reply(t("lookup_fail", lang), lang), state
        return reply(t("lookup_need", lang), lang), state
    if intent in ("greeting",):
        return reply(t("greeting", lang), lang, chips=CHIPS["start"][lang]), state
    if intent == "other":
        if ctx.get("allow_llm", True) and llm_configured():
            text_ai = call_llm(text, menu, lang)
            if text_ai:
                return reply(text_ai, lang, mode="ai", chips=CHIPS["start"][lang]), state
        return reply(t("fallback", lang), lang, chips=CHIPS["start"][lang]), state
    result, chips = answer_info(intent, text, menu, lang)
    return reply(result["answer"], lang, chips=chips), state


def answer_info(intent, text, menu, lang):
    if intent in ("menu", "recommend"):
        if not menu:
            return {"answer": t("menu_empty", lang)}, []
        if intent == "recommend" and not any(re.search(p, text.lower()) for pats in CATEGORY_WORDS.values() for p in pats):
            picks = [i for i in menu if i.get("name") in RECOMMENDED] or menu[:5]
            return {"answer": t("recommend_intro", lang) + "\n" + format_menu(picks, lang) + t("menu_more", lang)}, CHIPS["start"][lang][:2]
        items, label = filter_menu(text, menu)
        if not items:
            return {"answer": t("menu_empty", lang)}, []
        if not label:
            cats = sorted({localize_menu_item(i, lang)["category"] for i in menu})
            head = {"ru": "В меню разделы: ", "kk": "Мәзір бөлімдері: ", "en": "Menu sections: "}[lang] + ", ".join(cats) + "."
            first_by_category = list({i.get("category"): i for i in reversed(menu)}.values())[::-1]
            sample = {"ru": "\nПо одному блюду из каждого раздела:", "kk": "\nӘр бөлімнен бір тағам:", "en": "\nOne dish from each section:"}[lang]
            return {"answer": head + sample + "\n" + format_menu(first_by_category, lang) + t("menu_more", lang)}, []
        return {"answer": t("menu_intro", lang, filter=f" ({label})" if label else "") + "\n" + format_menu(items, lang) + t("menu_more", lang)}, []
    if intent == "payment":
        return {"answer": t("payment_info", lang, amount=DEPOSIT)}, []
    if intent == "cancel":
        return {"answer": t("cancel_info", lang)}, []
    if intent == "hours":
        return {"answer": t("hours_info", lang)}, CHIPS["start"][lang][:2]
    if intent == "contacts":
        return {"answer": t("contacts_info", lang, **restaurant_info())}, []
    if intent == "tables":
        return {"answer": t("tables_info", lang)}, CHIPS["start"][lang][:2]
    if intent == "thanks":
        return {"answer": t("thanks", lang)}, []
    return {"answer": t("fallback", lang)}, CHIPS["start"][lang]


def next_question(booking, state, ctx, lang, now, availability_only=False):
    """Определяет следующий шаг: спросить недостающее, проверить свободные столы или подтвердить."""
    for key, chips in (("date", "date"), ("time", "time"), ("guests", "guests")):
        if key not in booking:
            booking["awaiting"] = key
            state["booking"] = booking
            return t("ask_" + key, lang), CHIPS[chips][lang]
    if "table" not in booking:
        check = ctx.get("check_slot")
        if not check:
            booking["awaiting"] = "time"
            return t("ask_time", lang), CHIPS["time"][lang]
        result = check(booking["date"], booking["time"], int(booking["guests"]), booking.get("zone"))
        values = dict(date=human_date(booking["date"], lang), time=booking["time"], guests=booking["guests"],
                      gw=guests_word(int(booking["guests"])))
        if not result.get("table"):
            booking.pop("time", None)
            booking["awaiting"] = "time"
            alts = result.get("alternatives", [])[:4]
            text = t("not_free", lang, **values) + (t("alternatives", lang, times=", ".join(alts)) if alts else t("no_alternatives", lang))
            return text, alts or CHIPS["date"][lang]
        booking["table"] = result["table"]
        booking["zone_actual"] = result.get("zone", "hall")
        booking["deposit"] = bool(result.get("deposit"))
        zone_name = ZONE_NAMES[booking["zone_actual"]][li(lang)]
        text = t("free", lang, table=result["table"], zone=zone_name, **values)
        if booking.get("zone") == "terrace" and booking["zone_actual"] != "terrace":
            text += t("zone_fallback", lang)
        if availability_only and not booking.get("_offered"):
            booking["_offered"] = True
            booking["awaiting"] = "offer"
            return text + t("book_offer", lang), CHIPS["yesno"][lang][:1] + CHIPS["yesno"][lang][2:]
        prefix = text + " "
    else:
        prefix = ""
    if booking.get("awaiting") == "offer":
        booking["awaiting"] = None
    for key in ("name", "phone"):
        if key not in booking:
            booking["awaiting"] = key
            return prefix + t("ask_" + key, lang), []
    booking["awaiting"] = "confirm"
    deposit = t("deposit_note", lang, amount=DEPOSIT) if booking.get("deposit") else ""
    zone_name = ZONE_NAMES[booking.get("zone_actual", "hall")][li(lang)]
    return prefix + t("confirm", lang, date=human_date(booking["date"], lang), time=booking["time"],
                      guests=booking["guests"], table=booking["table"], zone=zone_name, name=booking["name"],
                      phone=booking["phone"], deposit=deposit), CHIPS["yesno"][lang]


def finish_booking(booking, state, ctx, lang):
    create = ctx.get("create_booking")
    state.pop("booking", None)
    if not create:
        return reply(t("booking_failed", lang, reason="—"), lang), state
    result = create({"customer_name": booking["name"], "phone": booking["phone"], "guests": int(booking["guests"]),
                     "reservation_date": booking["date"], "reservation_time": booking["time"],
                     "table_number": booking["table"], "preorder": [], "special_requests": []})
    if not result.get("success"):
        return reply(t("booking_failed", lang, reason=result.get("message", "")), lang, chips=CHIPS["start"][lang]), state
    values = dict(id=result["reservation_id"], table=booking["table"], date=human_date(booking["date"], lang),
                  time=booking["time"], amount=DEPOSIT)
    if result.get("payment_required"):
        label = {"ru": "Оплатить депозит", "kk": "Депозитті төлеу", "en": "Pay the deposit"}[lang]
        return reply(t("booked_pay", lang, **values), lang,
                     action={"type": "link", "url": result["payment_url"], "label": label}), state
    return reply(t("booked", lang, **values), lang), state


# ---------------------------------------------------------------------------
# Совместимость со старым API /api/assistant (вопрос-ответ без состояния)
# ---------------------------------------------------------------------------
def local_answer(question, menu, language="ru"):
    language = language if language in LANGS else detect_language(question)
    intent = classify_intent(question)
    if intent in ("booking", "availability"):
        return t("ask_date", language)
    if intent == "other":
        return t("fallback", language)
    if intent == "greeting":
        return t("greeting", language)
    return answer_info(intent, question, menu, language)[0]["answer"]


def answer_question(question, menu, language=None):
    language = language if language in LANGS else detect_language(question)
    if classify_intent(question) == "other" and llm_configured():
        text = call_llm(question, menu, language)
        if text:
            return {"answer": text, "mode": "ai"}
    return {"answer": local_answer(question, menu, language), "mode": "faq"}
