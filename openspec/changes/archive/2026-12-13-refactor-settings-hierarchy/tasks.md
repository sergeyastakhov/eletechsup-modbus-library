# Tasks

## 1. Базовый класс и наследники

- [x] 1.1 Разделить `SettingsBlock`: базовый класс оставляет опрос окна, подтверждение чтением, `raw()` для диагностики, `product_id`, `address`/`set_address`, `baudrate`/`parity`/`set_link`, `return_time_ms`/`set_return_time`, `factory_reset`. Проверка: тесты базовых записей семейства без своих настроек (`n43vd04`, `pwm8a04`).
- [x] 1.2 Добавить `AutoReportSettingsBlock`, `DualAutoReportSettingsBlock`, `RelationSettingsBlock` с перенесёнными свойствами и сеттерами. Проверка: тест MRO у `IOAXXSettingsBlock` и `R4D7G04SettingsBlock`; тесты автоотчёта и режима связи на своих семействах.
- [x] 1.3 Удалить `SettingsBlock.write(field, value)` и снять его требование; `raw()` задокументировать как диагностический. Проверка: тест, что строковой записи нет, а `raw` читает поле.

## 2. Семейные классы

- [x] 2.1 `PT21A01SettingsBlock(AutoReportSettingsBlock)` с `temperature_unit` и `set_temperature_unit`; свойство используется и разбором температуры. Проверка: тесты единицы и разбора.
- [x] 2.2 `PTDNC04SettingsBlock(AutoReportSettingsBlock)` с `resolution`/`set_resolution` и `timeout`/`set_timeout`. Проверка: тесты разрешения и таймаута, включая отказ устройства и `ValueNotStoredError`.
- [x] 2.3 `IOAXXSettingsBlock(RelationSettingsBlock, AutoReportSettingsBlock)` и `R4D7G04SettingsBlock(RelationSettingsBlock, DualAutoReportSettingsBlock)`. Проверка: тесты режима связи и раздельных периодов автоотчёта.
- [x] 2.4 Сборка каждого семейства создаёт блок своего класса; семейный пакет реэкспортирует класс. Проверка: тест типа `device.settings` для всех одиннадцати семейств.

## 3. Тесты и документация

- [x] 3.1 Переписать тесты, которые ждали `UnsupportedOperationError` от `set_auto_report`/`set_relation` у семейств без этих полей: проверять тип блока вместо отказа. Проверка: полный прогон, число кадров не изменилось.
- [x] 3.2 Обновить README (раздел настроек и примеры), `docs/FAMILIES.md`, CHANGELOG и версию по факту публикации 0.14.0. Проверка: `check_text.py`, `check_readme_links.py`, `read_version.py --tag`.

## 4. Интеграция

- [x] 4.1 Пересмотреть `migrate-eletechsup-block-api` в репозитории `ha-eletechsup`: заменить `settings.write(field, value)` на типизированные сеттеры, состав сущностей — на проверку типа блока, убрать правило про одну перезагрузку. Проверка: `openspec validate --strict` в корне интеграции.
