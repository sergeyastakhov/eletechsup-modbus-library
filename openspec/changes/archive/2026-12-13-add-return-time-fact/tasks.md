# Tasks

## 1. Признак

- [x] 1.1 Добавить `DeviceFamily.has_return_time: bool = True` и выставить `False` у `pta9b01` и `pta9b01_clone`. Проверка: тест фактов обоих семейств.
- [x] 1.2 `SettingsBlock.set_return_time` отклоняет запись по признаку до кадра; `return_time_ms` остаётся `None`. Проверка: тест PTA9B01 — отказ без кадров, чтение `None`, у соседнего семейства запись проходит.

## 2. Проверка и интеграция

- [x] 2.1 Прогнать `pytest --cov`, `ruff format --check`, `ruff check`, `mypy src`, `check_text.py`. Проверка: полный suite, покрытие не ниже 95 %.
- [x] 2.2 Обновить change интеграции `migrate-eletechsup-block-api`: сущность задержки создаётся только при `family.has_return_time`, оговорка про PTA9B01 из proposal убирается. Проверка: `openspec validate --strict` в корне интеграции.
