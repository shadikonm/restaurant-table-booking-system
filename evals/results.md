# Результаты замеров (ЛЗ 12)

Файл дописывается скриптом `evals/run_eval.py` при каждом прогоне. Ручные правки запрещены.

## rules — 2026-11-25 18:10
Модель/версия: rules-v1.3 (assistant_service.classify_intent); temperature=0, seed=42 (для LLM); примеров: 42 (сложных: 8); время прогона: 0.02 с
- accuracy: **0.833**  · macro F1: **0.814**  · accuracy на сложных: **0.375**
- доля отказов (unsure): 0.000; точность на отвеченных: 0.833
- F1 по классам: booking 0.82, availability 1.00, menu 0.80, recommend 1.00, payment 0.75, cancel 1.00, hours 0.67, contacts 1.00, tables 1.00, my_booking 1.00, thanks 1.00, greeting 0.00, other 0.55
- распределение предсказаний: {'booking': 8, 'availability': 4, 'menu': 4, 'recommend': 2, 'payment': 4, 'cancel': 4, 'other': 8, 'hours': 1, 'contacts': 2, 'tables': 3, 'my_booking': 1, 'thanks': 1}
- сырые ответы: `evals/runs/rules-v1.3_20261125_181035.jsonl`

| id | сообщение | эталон | ответ |
|---|---|---|---|
| q22 | Во сколько вы закрываетесь? | hours | other |
| q31 | Здравствуйте | greeting | other |
| q38 | стол | booking | other |
| q39 | а дорого у вас? | menu | other |
| q40 | хочу забронировать и узнать есть ли депозит | booking | payment |
| q41 | Сколько стоит бронь? | payment | booking |
| q42 | у вас есть что-нибудь без мяса до 3000? | menu | other |

## rules — 2026-11-25 18:10
Модель/версия: rules-v1.4 (assistant_service.classify_intent); temperature=0, seed=42 (для LLM); примеров: 42 (сложных: 8); время прогона: 0.02 с
- accuracy: **0.881**  · macro F1: **0.926**  · accuracy на сложных: **0.375**
- доля отказов (unsure): 0.000; точность на отвеченных: 0.881
- F1 по классам: booking 0.82, availability 1.00, menu 0.80, recommend 1.00, payment 0.75, cancel 1.00, hours 1.00, contacts 1.00, tables 1.00, my_booking 1.00, thanks 1.00, greeting 1.00, other 0.67
- распределение предсказаний: {'booking': 8, 'availability': 4, 'menu': 4, 'recommend': 2, 'payment': 4, 'cancel': 4, 'hours': 2, 'contacts': 2, 'tables': 3, 'my_booking': 1, 'thanks': 1, 'greeting': 1, 'other': 6}
- сырые ответы: `evals/runs/rules-v1.4_20261125_181036.jsonl`

| id | сообщение | эталон | ответ |
|---|---|---|---|
| q38 | стол | booking | other |
| q39 | а дорого у вас? | menu | other |
| q40 | хочу забронировать и узнать есть ли депозит | booking | payment |
| q41 | Сколько стоит бронь? | payment | booking |
| q42 | у вас есть что-нибудь без мяса до 3000? | menu | other |
