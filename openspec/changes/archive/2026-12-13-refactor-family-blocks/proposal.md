# Proposal

## Why

Модель библиотеки сложилась по мере добавления семейств и перестала быть ровной. Каналы достаются
четырьмя разными способами (`digital_output`, `analog_input`, `correction`, `pwm_frequency`), `state`
обозначает не состояние, а маски, а набор подсистем зашит в трёх местах: шесть хуков `Layout`, шесть
атрибутов объекта устройства и строковые имена в опросе. Добавление ШИМ потребовало правок в семи
файлах ядра; следующая возможность потребует того же.

Замеры по текущему коду: `device.py` — 679 строк и 40 публичных членов, три duck-typed протокола,
14 одинаковых заглушек `UnsupportedOperationError` в десяти `layout.py`, валидатор `_word`
скопирован дословно десять раз, семь раскладок возвращают `None` из `state_component`.
Аппаратный вариант объявлен, но ни одна раскладка его не читает — это пассивная метка.

## What Changes

- Ввести **блоки** как единственную форму подсистемы: `digital`, `analog`, `pwm`, `settings`,
  `service`. Блок владеет своими компонентами, опросом и записями; чего у семейства нет, того нет —
  заглушки исчезают.
- Ввести **каналы как объекты**: `device.digital.outputs[i]`, `device.digital.inputs[i]`,
  `device.analog.inputs[i]`, `device.pwm.outputs[i]`. У канала есть `value` (или `frequency`/`duty`
  у ШИМ) и методы записи на самом канале.
- Заменить `Layout` (ABC с шестью хуками) на сборку блоков: семейство объявляет
  `build(unit, profile) -> Blocks`, и `DeviceFamily` хранит эту функцию вместо класса раскладки.
- Один опрос `device.async_update()` по всем блокам семейства вместо `async_update_state`,
  `async_update_settings`, `async_update_analog`, `async_update_corrections`, `async_update_pwm`.
- Перенести аналоговые коррекции в блок `analog`: коррекция — свойство канала, а не отдельная
  подсистема.
- Объединить настройки в один блок `settings` и убрать `SettingsSnapshot`: блок отдаёт те же поля
  (`address`, `baudrate`, `parity`, `return_time_ms`, `relation`, периоды автоотчёта) свойствами.
- Убрать аппаратные варианты: поле `variants`, `ensure_variant`, `UnknownVariantError`. Профили
  PTDNC04 сохраняют поведение, потому что вариант не менял ни карту, ни разбор.
- Переименовать описания каналов в профиле в `AnalogChannelSpec` и `PwmChannelSpec`, чтобы имя
  `PwmChannel` занял объект канала.
- Удалить три duck-typed протокола и общий валидатор `_word` вынести в один модуль.
- Поднять версию до `0.14.0`. Обратная совместимость не нужна: старые имена удаляются, интеграция
  переходит на новый API отдельным изменением.

Поведение разбора кадров не меняется: карты регистров, коды, проверки и тексты ошибок остаются теми
же, меняется форма, в которой они доступны вызывающему коду.

## Capabilities

### New Capabilities

Нет: новых семейств и новых устройств это изменение не добавляет.

### Modified Capabilities

- `eletechsup-modbus-device`: объект устройства строится из блоков, каналы становятся объектами,
  опрос один, `state`/`analog`/`corrections`/`pwm_*` заменяются блоками.
- `eletechsup-modbus-families`: профиль описывает каналы спецификациями, семейство предоставляет
  сборку блоков вместо раскладки; требование об аппаратном варианте удаляется.

### Removed Capabilities

Нет. Требование «Аппаратный вариант обязателен и не угадывается» удаляется из
`eletechsup-modbus-families` как отдельная дельта.

## Impact

- Новые модули `src/eletechsup_modbus_library/blocks.py` и `channels.py`.
- `device.py` сокращается до сборки блоков и опроса; `layouts.py` удаляется.
- `profiles.py`: `AnalogChannelSpec`, `PwmChannelSpec`, профиль без `variants`.
- `families/base.py`: поле `build` вместо `layout`.
- Десять пакетов семейств: `layout.py` превращается в `build()`; компоненты не меняются, кроме
  вынесенного валидатора.
- `errors.py`: удаляется `UnknownVariantError`.
- `registry.py`, `__init__.py`: новые экспорты, удаление `Layout`, `ensure_variant`,
  `SettingsSnapshot`.
- Тесты: переписываются все десять файлов семейств и общие (`test_contract`, `test_writes`,
  `test_state`, `test_profiles`).
- README, `docs/FAMILIES.md`, CHANGELOG, `pyproject.toml` (0.14.0).
- Интеграция `ha-eletechsup` переходит на новый API в своём изменении со ссылкой на это.
