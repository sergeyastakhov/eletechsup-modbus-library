# Proposal

## Why

R4D7G04 сейчас сбрасывается кадром `FF 06 00 FB 00 00`: адрес `0xFF` — не стандартный
широковещательный 0, но на шине такой кадр задевает все модули, и вызывающий код обязан собрать
отдельный юнит. Живой опыт (`docs/r4d7g04/DEVICE-FACTS.md` §11, `RESEARCH-LOG.md`) показывает, что
тот же заводской сброс доступен по адресу самого модуля записью кода 8 в `0x00FE`; настройки, адрес,
скорость и чётность сбрасываются, коэффициенты коррекции остаются.

## What Changes

- Семейство R4D7G04 объявляет сброс кодом скорости 8 (`ResetStyle.SPEED_CODE`, `reset_code=8`) и
  больше не требует юнит на `0xFF`.
- Публичный API не меняется: `async_factory_reset(reset_unit=...)` сохраняет сигнатуру; для этого
  семейства параметр `reset_unit` не нужен и на кадр не влияет.
- Обновляются тесты, `README.md`, `CHANGELOG.md` и факты устройства.

## Capabilities

### New Capabilities

Нет.

### Modified Capabilities

- `eletechsup-modbus-r4d7g04`: сброс выполняется кодом скорости на адрес модуля, а не кадром на
  специальный адрес.

## Impact

- `src/eletechsup_modbus_library/families/family_r4d7g04/family.py`.
- `tests/test_r4d7g04.py`.
- `README.md`, `CHANGELOG.md`, `docs/r4d7g04/DEVICE-FACTS.md`.
- Интеграции не касается: она сброс не вызывает, а сигнатура API остаётся прежней.
