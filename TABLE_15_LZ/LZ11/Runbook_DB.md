# Восстановление SQLite на локальной копии

Владелец — Шадияра. Жанерке проверяет целостность и дымовые тесты. Симптом — ошибка чтения базы, нарушение её целостности или потеря записи после изменения. Снять приложенный лог и остановить операции записи в затронутом экземпляре. Перед тестом выбрать отдельную папку.

```bash
export DATABASE_PATH="$PWD/demo/restaurant.db"
export BACKUP_DIR="$PWD/demo/backups"
python src/maintenance.py backup
python src/maintenance.py restore demo/backups/ИМЯ_ПРОВЕРЕННОЙ_КОПИИ.db
python -c 'import os, sqlite3; c=sqlite3.connect(os.environ["DATABASE_PATH"]); print(c.execute("PRAGMA integrity_check").fetchone())'
```

Сохранить отдельную копию проблемной базы до восстановления. После команды restore проверить PRAGMA и повторно открыть существующую бронь. Перезапустить приложение и открыть главную, /health и отчёт. При ошибке целостности остановиться и обратиться к Шадияре для выбора другой подтверждённой копии.

3 декабря штатная процедура вернула confirmed вместо тестового cancelled. Проверка SQLite вернула ok. Значение длительности и SHA находятся в local-proof.json.
