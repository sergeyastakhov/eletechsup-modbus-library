# Tasks

## 1. Семейство и профили

- [x] 1.1 `families/family_25io/`: `family.py` (ключ `25io`, адрес 1–63 только для чтения, скорость с кодами 0–7, чётность N/E/O = 0/1/2, задержка 1 мс и 255 шагов, сброс `0x00FB` по своему адресу, Product ID), `profiles.py` (`25IOA08` 2508, `25IOB16` 2516, `25IOC32` 2532), `components.py`, `layout.py`, `__init__.py`. Проверка: `tests/test_profiles.py` и новый `tests/test_25io.py` находят три профиля и одно описание семейства.
- [x] 1.2 Реестр: `PROFILES_25IO` в `registry.py`. Проверка: `families()` содержит `25io`, `family_for("25io")` возвращает описание.

## 2. Цифровой блок

- [x] 2.1 `families/family_25io/blocks.py`: `CommandSet` (команды/катушки), `CommandSetState` (`0x0070`/`0x00C0`), `CoilSetState` (`0x0080`/`0x0090`), `DualCommandSetDigitalBlock` с кэшем набора и `async_detect_command_set()`. Проверка: тест на пробу `FC01` в обе стороны и на проброс таймаута.
- [x] 2.2 Чтение: `async_update` читает только компонент активного набора, `outputs_mask`/`inputs_mask`/`output_bit`/`input_bit` работают в обоих наборах. Проверка: тест с двумя разными масками.
- [x] 2.3 Запись: `write_output` и `set_outputs_mask` по правилам набора, подтверждение чтением маски, `ValueNotStoredError` при расхождении. Проверка: тесты `FC06`+`FC16` и `FC05`+`FC15` на mock-юните.
- [x] 2.4 `send_command`: отображение `DOControlCommand` в коды набора команд, отказ в наборе катушек до кадра. Проверка: тест `TOGGLE` и тест отказа.
- [x] 2.5 Дамп: `async_read_raw` отдаёт регистры активного набора. Проверка: тест на состав дампа в обоих наборах.
- [x] 2.6 Диагностика: `command_set` — публичное свойство со строкой `commands`/`coils` и `None` до определения, без отдельного кадра; запись в `DEVICE-FACTS` о том, что интеграция выводит его полем в файле диагностики. Проверка: тест значения до и после определения.

## 3. Настройки

- [x] 3.1 `IO25SettingsBlock` (`RelationSettingsBlock` + `AutoReportSettingsBlock`), поля `0x00F7`–`0x00FF`. Проверка: тест чтения настроек и перечислений.
- [x] 3.2 Запись: скорость и чётность с проверкой чтением, адрес отклоняется, задержка 0–255 мс, сброс `0x00FB = 0`. Проверка: тесты записи и отказов до кадра.

## 4. Документация и выпуск

- [x] 4.1 `docs/FAMILIES.md` и `docs/README.md`: 25IO из «только документация» в «реализовано». Проверка: `scripts/check_readme_links.py`.
- [x] 4.2 Версия 0.16.0, запись в `CHANGELOG.md`. Проверка: `tests/test_packaging.py`.
- [x] 4.3 Полный прогон: `pytest --cov`, `ruff format --check`, `ruff check`, `mypy --strict`. Проверка: отчёт в конце задачи.
