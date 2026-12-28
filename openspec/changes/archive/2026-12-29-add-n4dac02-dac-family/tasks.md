# Tasks

## 1. Переименование публичных типов

- [x] 1.1 Переименовать `AnalogChannel` → `AnalogInput`, `PwmChannel` → `PwmOutput` в `channels.py`, `AnalogBlock` → `AnalogInputBlock`, `PwmBlock` → `PwmOutputBlock` в `blocks.py`, `AnalogChannelSpec` → `AnalogInputSpec`, `PwmChannelSpec` → `PwmOutputSpec` в `profiles.py`; поле `DeviceProfile.pwm_channels` → `pwm_outputs`, поля `Blocks.analog`/`.pwm` → `analog_inputs`/`pwm_outputs` и одноимённые атрибуты `EletechsupDevice`; обновить аннотации, импорты и сборки семейств. Проверка: затронутые тесты семейств N4AIA, N43VD04, R4D7G04, температурных датчиков и PWM8A04, `test_profiles.py` и `mypy src` зелёные.
- [x] 1.2 Удалить старые имена из корневого `__init__.py` и экспортировать `AnalogInputBlock`, `AnalogInput`, `PwmOutputBlock`, `PwmOutput`, `AnalogInputSpec`, `PwmOutputSpec`; проверить, что старые типы не входят в `__all__` и отсутствуют как атрибуты корня, `blocks.py`, `channels.py` и `profiles.py`, старые `Blocks.analog`/`.pwm`, `EletechsupDevice.analog`/`.pwm` и `DeviceProfile.pwm_channels` недоступны, а прямой импорт старого типа поднимает `ImportError`. Проверка: новый `tests/test_public_api.py`.
- [x] 1.3 Обновить оставшиеся импорты и проверки типов в тестах, примеры, текущую документацию (`README.md`, `docs/ARCHITECTURE.md`) и действующие спецификации на новые типы и имена полей/свойств. Проверка: в активном коде, тестах, актуальной документации и спецификациях нет старых имён; `check_text.py` и `check_readme_links.py` зелёные.

## 2. Контракт аналогового выхода в профиле

- [x] 2.1 Добавить в `profiles.py` `AnalogOutputSpec` (`key`, `terminal`, `minimum`, `maximum`, `scale`) и поле `DeviceProfile.analog_outputs` по умолчанию пустое; проверить уникальность ключей/клемм, `minimum < maximum` и `scale > 0` до создания профиля. Проверка: `tests/test_profiles.py` — корректный профиль с двумя выходами создаётся, дубли и пустая ширина диапазона отклоняются.
- [x] 2.2 Экспортировать `AnalogOutputSpec` из корневого `__init__.py` и описать новые поля в `docs/ARCHITECTURE.md`; проверить, что профили без аналоговых выходов сохраняют пустой кортеж и прежний разбор. Проверка: тест импорта и `test_profiles.py`.

## 3. Блок аналоговых выходов и объект устройства

- [x] 3.1 Добавить `AnalogOutputChannel` в `channels.py`: свойства `.value` и `.coefficient`, методы `set_voltage()` и `set_coefficient()`; проверить типы возвращаемых значений и `None` до опроса. Проверка: новый `tests/test_analog_outputs.py`.
- [x] 3.2 Добавить `AnalogOutputBlock` в `blocks.py`, поле `Blocks.analog_outputs` и свойство `EletechsupDevice.analog_outputs`; включить новый блок в `Blocks.present()` в стабильном порядке; проверить `None` для семейства без выходов. Проверка: тест отсутствующего блока и состава `Blocks.present()`.
- [x] 3.3 Реализовать чтение уставок `AnalogOutputBlock.async_update()` одним `FC03` на объявленные каналы и `async_read_raw()` с коэффициентами без изменения кэша; проверить `None` до первого опроса и одно событие чтения. Проверка: mock-юнит с адресами уставок.
- [x] 3.4 Реализовать `set_voltage()`: проверка номера канала, границ и масштаба до кадра, один `FC06`, обратное чтение и `ValueNotStoredError`; проверить, что другой канал не меняется и `FC16` не отправляется. Проверка: тест успешной записи, расхождения, границ и номера канала.
- [x] 3.5 Реализовать `async_update_coefficients()`, `set_coefficient()` и свойство `.coefficient`: один `FC03` на коэффициенты по требованию, один `FC06` на запись, проверка чтением, допустимые `0..65535`; `.value` не меняется. Проверка: тест чтения/записи коэффициентов и отсутствия их в обычном опросе уставок.
- [x] 3.6 Обновить `docs/ARCHITECTURE.md` разделом о новом блоке и проверить, что публичные экспорты `AnalogOutputBlock`, `AnalogOutputChannel`, `AnalogOutputSpec` доступны из корня пакета. Проверка: тест импорта и `check_text.py`.

## 4. Семейство N4DAC02

- [x] 4.1 Создать `families/family_n4dac02/components.py`: `N4DAC02Outputs` на `0x0000–0x0001`, `N4DAC02Coefficients` на `0x0007–0x0008`, `N4DAC02Settings` с полями `address`/`baudrate_code` в `0x000E–0x000F`; проверить `register_ranges`, writable-валидаторы и отсутствие лишних регистров. Проверка: тест Component-классов.
- [x] 4.2 Объявить `FAMILY_N4DAC02`: `key="n4dac02"`, адрес 1–254 сразу, скорости 1200–19200 по кодам 0–4, `parity_codes={}`, `has_product_id=False`, `has_return_time=False`, `reset_style=ResetStyle.SPEED_CODE`, `reset_code=5`, `setpoints_volatile=False`. Проверка: тест флагов и границ семейства.
- [x] 4.3 Объявить единственный профиль `N4DAC02` с `out_1`/`out_2` на `O1`/`O2`, диапазонами 0,05–5,40 / 0,10–10,25 В и масштабом 0,01 В; проверить отсутствие digital/analog/pwm и Product ID. Проверка: `test_n4dac02.py::test_profile`.
- [x] 4.4 Собрать блоки `analog_outputs` и `settings` в `layout.py`; проверить, что `build()` не создаёт `digital`, `analog_inputs`, `pwm_outputs`, `service`, а `device.async_update()` отправляет один запрос уставок и один запрос настроек. Проверка: mock-юнит и события запросов.
- [x] 4.5 Покрыть поведение уставок: чтение одного окна `0x0000` ×2, запись одного `FC06` в `0x0000`/`0x0001`, границы 5/540 и 10/1025, `ValueOutOfRangeError` до кадра, `ValueNotStoredError` при расхождении, `.value` не меняется от коэффициента и нагрузки. Проверка: тесты с mock-юнитом и точными кадрами.
- [x] 4.6 Покрыть коэффициенты: чтение `0x0007–0x0008` одним `FC03`, запись в один `FC06`, значения 0/1/65535, проверка чтением, отсутствие коэффициентов в обычном опросе. Проверка: тесты коэффициентов.
- [x] 4.7 Покрыть настройки: адрес 1–254 и немедленное применение без обратного чтения, 0/255 отклоняются; скорость 0–4 после перезапуска, 38400 отклоняется; отсутствие чётности и задержки поднимает `UnsupportedOperationError`; сброс кодом 5 не читается обратно. Проверка: тесты настроек и сброса.
- [x] 4.8 Покрыть отсутствие цифровых/аналоговых входов и ШИМ: `device.digital`, `device.analog_inputs`, `device.pwm_outputs` равны `None`, цифровые операции отклоняются без кадров; проверить, что данные профилей прежних семейств не изменились. Проверка: регрессионные тесты.

## 5. Регистрация, документация и релиз

- [x] 5.1 Зарегистрировать `PROFILES_N4DAC02` в `registry.py`, экспортировать `FAMILY_N4DAC02` и профиль; проверить `family_for("n4dac02")`, `profiles_for_family("n4dac02")`, отсутствие поиска по Product ID и неизменность прежних профилей. Проверка: тесты реестра.
- [x] 5.2 Обновить `docs/FAMILIES.md`, README (описание семейства и диапазонов), `CHANGELOG.md` (включая breaking-запись о переименовании типов) и версию `0.20.0` в `pyproject.toml`/`__init__.py`; проверить `check_readme_links.py` и `check_text.py`.
- [x] 5.3 Добавить/обновить README-пример управления выходами (`device.analog_outputs.outputs[...]`) и документацию ограничений: `.value` — уставка, коэффициенты — отдельный кэш, фактический выход не измеряется. Проверка: `check_readme_links.py`, просмотр приведённого примера.
- [x] 5.4 Прогнать полный набор: `pytest --cov`, `ruff format --check`, `ruff check`, `mypy src`; проверить покрытие новых файлов и отсутствие изменений в поведении старых семейств. Проверка: отчёт команд и зелёный CI-профиль.

## Workflow follow-up

- После ревью и живой проверки через интеграцию — архивировать change.
