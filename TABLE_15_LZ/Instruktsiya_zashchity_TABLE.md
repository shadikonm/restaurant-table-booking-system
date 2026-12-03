# Как защищать 15 ЛЗ по проекту TABLE

Выполнили совместно: Акимгереева Шадияра, Ахметова Зарина и Алпысбаева Жанерке. Группа АЖ-43.

Шадияра — управление проектом и backend. Зарина — аналитика и интерфейс. Жанерке — QA, CI/CD и ИИ.

Откройте README репозитория, доску и локальный TABLE. Адрес сайта берите из терминала после запуска. Подготовьте тестовый аккаунт, будущую дату, стол на двоих и доступ к админке. Для основного показа удобно использовать один браузер с отдельными вкладками гостя и администратора.

Сначала откройте GitHub и отчёт нужной недели. На сайте покажите один результат, связанный с этой работой. При проблеме с локальным запуском используйте PDF из ЛЗ 11, схему SQLite из ЛЗ 15 и исходный отчёт CI в Actions.

[Репозиторий](https://github.com/shadikonm/restaurant-table-booking-system) · [GitHub Project](https://github.com/users/shadikonm/projects/2/views/1)

## ЛЗ 1. Рынок труда и выбор проекта

**Кто говорит:** Шадияра. Почему выбрали задачу ресторана, какие навыки PM требуются и какой урок взяли из кейса Knight Capital.
- **Что открыть:** [отчёт Word](LZ01/TABLE_LZ01_Otchet.docx) и [frequency.csv](LZ01/frequency.csv). Покажи три частоты из вакансий и связь с вашим проектом.
- **В GitHub:** [Карточка проекта в README; выборка вакансий](https://github.com/shadikonm/restaurant-table-booking-system/blob/main/README.md) · [Выборка вакансий](https://github.com/shadikonm/restaurant-table-booking-system/tree/main/labs/artifacts/LZ01)
- **На сайте:** На главной покажи вход в бронирование. Скажи, что Асет попросил заменить ручной приём заявок по звонкам и сообщениям.

## ЛЗ 2. Модель поставки и рабочее пространство

**Кто говорит:** Шадияра. Сравнили три модели и выбрали три инкремента с недельной работой на доске.
- **Что открыть:** [отчёт Word](LZ02/TABLE_LZ02_Otchet.docx) и [ADR-001.md](LZ02/ADR-001.md). Покажи решение и почему объём можно уточнять по ходу семестра.
- **В GitHub:** [ADR-001 и доска проекта](https://github.com/shadikonm/restaurant-table-booking-system/blob/main/docs/adr/ADR-001-delivery-model.md) · [GitHub Project](https://github.com/users/shadikonm/projects/2/views/1)
- **На сайте:** Назови один законченный результат — от выбора свободного стола до номера брони. Живой прогон оставь для ЛЗ 4 и 15.

## ЛЗ 3. Бизнес-кейс, устав и финмодель

**Кто говорит:** Шадияра. Оценили, как самообслуживание могло бы сократить ручную обработку заявки.
- **Что открыть:** [отчёт Word](LZ03/TABLE_LZ03_Otchet.docx) и [TCO_3_mes.xlsx](LZ03/TCO_3_mes.xlsx). Покажи допущение 4 → 1 минута, расчёт 1,8 млн ₸ в год и отметь 0 ₸ фактических расходов.
- **В GitHub:** [Отчёт ЛЗ 3 и финансовые материалы](https://github.com/shadikonm/restaurant-table-booking-system/blob/main/labs/lab-03.md) · [Финансовые материалы](https://github.com/shadikonm/restaurant-table-booking-system/tree/main/labs/artifacts/LZ03)
- **На сайте:** Покажи, где гость сам выбирает дату и стол. Эффект для ресторана обсуждай по модели, фактического замера нет.

## ЛЗ 4. Интервью, требования и story map

**Кто говорит:** Зарина. Из двух интервью вывели требования, составили карту пути гостя и критерии приёмки.
- **Что открыть:** [отчёт Word](LZ04/TABLE_LZ04_Otchet.docx) и [Story_Map_TABLE.png](LZ04/Story_Map_TABLE.png). Покажи путь гостя и рядом историю из Backlog_TABLE.csv.
- **В GitHub:** [Требования и Issue #29](https://github.com/shadikonm/restaurant-table-booking-system/blob/main/docs/requirements/functional-requirements.md) · [Issue #29](https://github.com/shadikonm/restaurant-table-booking-system/issues/29)
- **На сайте:** Выбери дату, гостей, зал или террасу. Создай бронь, покажи номер в кабинете и объясни критерий готовности.

## ЛЗ 5. WBS, RACI и зависимости

**Кто говорит:** Шадияра. Разложили работу на пакеты, назначили ответственность и проверили, хватит ли времени.
- **Что открыть:** [отчёт Word](LZ05/TABLE_LZ05_Otchet.docx) и [WBS_capacity.xlsx](LZ05/WBS_capacity.xlsx). Сравни 150 ч плана и 153 ч доступности. В RACI покажи, кто отвечает за бронирование, интерфейс и проверку.
- **В GitHub:** [Карта зависимостей и артефакты ЛЗ 5](https://github.com/shadikonm/restaurant-table-booking-system/blob/main/docs/plan/dependencies.md) · [Артефакты WBS](https://github.com/shadikonm/restaurant-table-booking-system/tree/main/labs/artifacts/LZ05)
- **На сайте:** На странице выбора стола объясни зависимость. Сначала проверка свободного интервала, затем создание брони и отображение в кабинете.

## ЛЗ 6. Монте-Карло и Planning Poker

**Кто говорит:** Шадияра. Оценили диапазон сроков на исторических данных и зафиксировали доработку админпанели после обсуждения 1 октября.
- **Что открыть:** [отчёт Word](LZ06/TABLE_LZ06_Otchet.docx) и [TABLE_Forecast.pptx](LZ06/TABLE_Forecast.pptx). Покажи 10 000 прогонов, P85 в девять недель для исходной выборки и почему при учёте только completed срок меняется.
- **В GitHub:** [Planning_Poker.md и ноутбук в артефактах ЛЗ 6](https://github.com/shadikonm/restaurant-table-booking-system/blob/main/Planning_Poker.md) · [Ноутбук и графики](https://github.com/shadikonm/restaurant-table-booking-system/tree/main/labs/artifacts/LZ06)
- **На сайте:** Покажи админский дашборд, появившийся после обсуждения 1 октября. Индивидуальные оценки покера не сохранились.

## ЛЗ 7. RAID и защитные меры

**Кто говорит:** Жанерке, Шадияра дополняет. Описали 24 риска. Выбрали меры для конфликтов брони, доступа к админке и сохранности данных.
- **Что открыть:** [отчёт Word](LZ07/TABLE_LZ07_Otchet.docx) и [raid.md](LZ07/raid.md). Открой риск двойной брони и его владельца. Свяжи риск с проверкой целостности в SQLite.
- **В GitHub:** [Модель угроз и тест целостности](https://github.com/shadikonm/restaurant-table-booking-system/blob/main/threat-dragon.json) · [Тест целостности](https://github.com/shadikonm/restaurant-table-booking-system/blob/main/tests/test_integrity.py)
- **На сайте:** Зайди в админку через вход. На тестовых данных можно показать, что занятый интервал не выдаётся как свободный.

## ЛЗ 8. SoW, SLA/SLO, бюджет

**Кто говорит:** Шадияра. Определили состав поставки, измеримые цели сервиса и стоимость будущей эксплуатации.
- **Что открыть:** [отчёт Word](LZ08/TABLE_LZ08_Otchet.docx) и [Budget_2027_3_mes.xlsx](LZ08/Budget_2027_3_mes.xlsx). Покажи 719 400 ₸ на год в модели. В SLO_SLA.md открой пример допустимых ошибок для поиска столов.
- **В GitHub:** [Отчёт ЛЗ 8 и финансовые материалы](https://github.com/shadikonm/restaurant-table-booking-system/blob/main/labs/lab-08.md) · [Бюджетные материалы](https://github.com/shadikonm/restaurant-table-booking-system/tree/main/labs/artifacts/LZ08)
- **На сайте:** Открой поиск свободных столов. Объясни, что именно считается успешной попыткой и для какого сценария измеряется время.

## ЛЗ 9. Два спринта и метрики

**Кто говорит:** Шадияра. Проследили закрытия по двум неделям и отдельно рассчитали время от создания до закрытия карточки.
- **Что открыть:** [отчёт Word](LZ09/TABLE_LZ09_Otchet.docx) и [Flow.xlsx](LZ09/Flow.xlsx). Покажи 13 и 26 закрытий по Астане и поясни, какие даты использовались.
- **В GitHub:** [Доска и правила DoR / DoD](https://github.com/shadikonm/restaurant-table-booking-system/blob/main/docs/process/DoR_DoD.md) · [Доска спринтов](https://github.com/users/shadikonm/projects/2/views/1) · [Закрытые Issues](https://github.com/shadikonm/restaurant-table-booking-system/issues?q=is%3Aissue+is%3Aclosed)
- **На сайте:** Покажи результат одной истории, например создание брони #29. Источник чисел — GitHub Issues.

## ЛЗ 10. CI/CD и DORA

**Кто говорит:** Жанерке. Проверили автоматические проверки, релиз и данные о развёртываниях.
- **Что открыть:** [отчёт Word](LZ10/TABLE_LZ10_Otchet.docx) и [DORA.xlsx](LZ10/DORA.xlsx). Покажи частоту 0 для production. Остальные метрики production имеют статус Н/Д.
- **В GitHub:** [Actions, workflow CI и предварительный релиз](https://github.com/shadikonm/restaurant-table-booking-system/blob/main/.github/workflows/ci.yml) · [Actions](https://github.com/shadikonm/restaurant-table-booking-system/actions) · [Релиз v1.0.0-rc1](https://github.com/shadikonm/restaurant-table-booking-system/releases/tag/v1.0.0-rc1)
- **На сайте:** В отдельной вкладке открой /health локального сайта. Живой сайт подтверждает запуск на ноутбуке.

## ЛЗ 11. Тесты, внешняя проверка и сбой

**Кто говорит:** Жанерке, Зарина показывает интерфейс. Собрали 43 успешных автотеста, протокол проверки 24 октября и доказательство работы PDF.
- **Что открыть:** [отчёт Word](LZ11/TABLE_LZ11_Otchet.docx) и [UAT_24_oct.csv](LZ11/UAT_24_oct.csv). Покажи четыре действия Амины и Фаризы и их предложение. Затем открой Tests_43.csv.
- **В GitHub:** [Тесты и исправление оплаты в PR #48](https://github.com/shadikonm/restaurant-table-booking-system/tree/main/tests) · [PR #48](https://github.com/shadikonm/restaurant-table-booking-system/pull/48)
- **На сайте:** Покажи бронь, меню, кабинет и отмену. В админке открой Отчёты → PDF. Экспорт — результат предложения проверяющих.

## ЛЗ 12. Оценка ИИ-функции

**Кто говорит:** Жанерке. Измерили качество классификации обращений. Qwen правильно разобрал 22 из 30 примеров.
- **Что открыть:** [отчёт Word](LZ12/TABLE_LZ12_Otchet.docx) и [Metrics.csv](LZ12/Metrics.csv). Покажи ошибки по классу «аккаунт» и одну строку исходного ответа в results_ollama.csv.
- **В GitHub:** [Набор примеров и скрипт эксперимента](https://github.com/shadikonm/restaurant-table-booking-system/tree/main/evals) · [Результаты оценки](https://github.com/shadikonm/restaurant-table-booking-system/tree/main/labs/artifacts/LZ12)
- **На сайте:** Открой помощника и спроси о брони столика. Поясни, что режим на сайте зависит от конфигурации, а 22/30 относится к сохранённому эксперименту.

## ЛЗ 13. ИИ-ассистент PM

**Кто говорит:** Жанерке, Шадияра объясняет сверку. Скрипт считает данные GitHub, модель помогает с текстом, команда сверяет утверждения.
- **Что открыть:** [отчёт Word](LZ13/TABLE_LZ13_Otchet.docx) и [PM_assistant/reports/verification.csv](LZ13/PM_assistant/reports/verification.csv). Покажи два исправления из восьми проверенных полей. Открой обе сводки периодов.
- **В GitHub:** [Скрипт project_report.py, Weekly PM Report в Actions и исходные отчёты](https://github.com/shadikonm/restaurant-table-booking-system/blob/main/scripts/project_report.py) · [Weekly PM Report](https://github.com/shadikonm/restaurant-table-booking-system/actions/workflows/pm_weekly.yml) · [Отчёты проекта](https://github.com/shadikonm/restaurant-table-booking-system/tree/main/reports/project)
- **На сайте:** В браузере покажи Actions и сравни с двумя отчётами. Сценарий ЛЗ 13 работает с данными репозитория.

## ЛЗ 14. WSJF, статус и решение Асета

**Кто говорит:** Шадияра. Ранжировали десять инициатив и показали заказчику варианты по срокам. Асет выбрал сохранить срок.
- **Что открыть:** [отчёт Word](LZ14/TABLE_LZ14_Otchet.docx) и [Dashboard.html](LZ14/Dashboard.html). Покажи статус, затем первые строки WSJF.xlsx. Объясни, почему повторная приёмка вверху.
- **В GitHub:** [Статус проекта и артефакты ЛЗ 14](https://github.com/shadikonm/restaurant-table-booking-system/blob/main/docs/status-dashboard.md) · [WSJF](https://github.com/shadikonm/restaurant-table-booking-system/tree/main/labs/artifacts/LZ14)
- **На сайте:** В админке покажи выгрузку PDF как конкретный результат. Срок и приоритеты обсуждай по управленческому дашборду.

## ЛЗ 15. Общая защита TABLE

**Кто говорит:** Все трое. Связываем задачу ресторана, работающий сценарий и доказательства поставки.
- **Что открыть:** [отчёт Word](LZ15/TABLE_LZ15_Otchet.docx) и [TABLE_Defense.pptx](LZ15/TABLE_Defense.pptx). По очереди покажите требования, результат сохранения брони, CI и ИИ.
- **В GitHub:** [Оглавление всех ЛЗ, код системы и схема базы](https://github.com/shadikonm/restaurant-table-booking-system/tree/main/labs) · [Код Flask](https://github.com/shadikonm/restaurant-table-booking-system/blob/main/src/app.py) · [Схема SQLite](https://github.com/shadikonm/restaurant-table-booking-system/blob/main/docs/database/er-diagram.md)
- **На сайте:** Зарина ведёт путь гостя, Шадияра показывает конфликт брони и схему SQLite, Жанерке — тесты, PDF и результаты ИИ.

## Куда положить обновлённые отчёты

Эта инструкция ведёт на уже существующие страницы GitHub. Обновлённые отчёты Word и PDF лежат в архиве. Для совместной сдачи можно положить папки LZ01–LZ15 и эту инструкцию в отдельный каталог в репозитории, затем добавить ссылку в README. В репозиторий для сдачи включайте только выбранные материалы команды.
