# Tasks

## 1. Переименования

- [x] 1.1 `const.py`: `BAUDRATES` → `BAUDRATE_BY_CODE`, `BAUDRATE_CODES` → `CODE_BY_BAUDRATE`, `HOLDING_SETTINGS_*` и поля окна → `SETTINGS_*`, `HOLDING_OUTPUTS`/`HOLDING_INPUTS` → `OUTPUT_MASK_REGISTER`/`INPUT_MASK_REGISTER`, `COIL_OUTPUT_START` → `OUTPUT_REGISTER_START`, `MAX_RETURN_TIME_LIMIT` → `MAX_RETURN_TIME_STEPS_LIMIT`, `MAX_REGISTER_VALUE` → `MAX_WORD`, `SIGN_BIT` → `WORD_SIGN_BIT`. Проверка: `ruff` и `mypy` не находят старых имён.
- [x] 1.2 Обновить импорты и использования во всех семействах, блоках, `profiles.py`, тестах и `__init__.py`. Проверка: полный прогон тестов.

## 2. Предел задержки ответа

- [x] 2.1 Удалить из `const.py` `MAX_RETURN_TIME_STEPS` и `MAX_RETURN_TIME_MS`; сделать `DeviceFamily.max_return_time_steps` обязательным полем без значения по умолчанию. Проверка: семейство без предела не собирается, тест на обязательность.
- [x] 2.2 Каждое семейство объявляет предел и шаг в своём `const.py`: 25 × 40 мс у RYR, N4AIA, N43VD04, R4D7G04; 255 × 1 мс у 10IOAXX, 25IO; 1000 × 1 мс у N4VIA02, PT21A01, PTDNC04, PWM8A04. Проверка: тест сверяет `max_return_time_steps` каждого профиля с ожидаемым значением.
- [x] 2.3 Убрать локальные `MAX_RETURN_TIME_STEPS` из `family_n4aia/components.py` и `family_pwm8a04/components.py` и локальную `MAX_RETURN_TIME_MS = 1000` из `family_n4via02/components.py`: компонент проверяет только слово, предел семейства проверяет `SettingsBlock._units_for_ms`. Проверка: `grep` не находит этих имён в пакетах семейств; тесты записи задержки на границах.

## 3. Уровни и имена файлов

- [x] 3.1 `FAMILY_10IOAXX_KEY` → `families/family_10ioaxx/const.py`, импорт в `family.py`. Проверка: тест реестра и `family_for("10ioaxx")`.
- [x] 3.2 `family_ryr/constants.py` → `family_ryr/const.py`, обновить импорты. Проверка: тесты RYR.
- [x] 3.3 `TemperatureUnit` → `family_pt21a01/const.py`, `TemperatureResolution` → `family_ptdnc04/const.py`, реэкспорт из корня пакета. Проверка: `from eletechsup_modbus_library import TemperatureUnit` работает, `const.py` их не содержит.
- [x] 3.4 `CorrectionKind` и `ResetStyle` → `families/base.py`, реэкспорт из корня. Проверка: `DeviceFamily` собирается, тесты профилей зелёные.

## 4. Дубли

- [x] 4.1 Во всех девяти `components.py` убрать локальные `WORD_MAX` и `_word`, перейти на `MAX_WORD` и `values.register_word`. Проверка: `grep` не находит `WORD_MAX` и `def _word` в пакетах семейств; тесты семейств зелёные.
- [x] 4.2 В `family_pwm8a04/components.py` убрать локальные копии `HOLDING_FACTORY_RESET`, `HOLDING_RETURN_TIME`, `HOLDING_ADDRESS`, `HOLDING_BAUDRATE`, `HOLDING_PARITY` и `MAX_BAUDRATE_CODE`/`MAX_PARITY_CODE`, если они совпадают с общими. Проверка: компонент импортирует общие имена.

## 5. Документация и проверки

- [x] 5.1 `CHANGELOG.md`: в записи 0.16.0 добавить строку о переименованиях и о пределе задержки; версию не поднимать. Проверка: `tests/test_packaging.py`.
- [x] 5.2 Полный прогон: `pytest --cov`, `ruff format --check`, `ruff check`, `mypy --strict`, `scripts/check_text.py`. Проверка: отчёт в конце задачи.
