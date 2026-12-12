# Tasks

## 1. Блок настроек

- [x] 1.1 Добавить `SettingsBlock.write(field, value)`: отказ `UnsupportedOperationError` для отсутствующего поля, запись через компонент, чтение блока и `ValueNotStoredError` при расхождении. Проверка: `tests/test_writes.py` — запись `temperature_unit` у `PT21A01` подтверждается чтением, отсутствующее поле и значение вне диапазона до кадра не доходят.

## 2. Проверка и выпуск

- [x] 2.1 Прогнать `pytest --cov`, `ruff format --check`, `ruff check`, `mypy src`; покрытие не ниже 95 %. Проверка: полный suite.
- [x] 2.2 Обновить CHANGELOG (0.14.0) и README, если `write` упоминается в разделе про настройки. Проверка: `check_text.py`, `check_readme_links.py`.
