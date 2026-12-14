# Proposal

## Why

`const.py` вырос стихийно: в нём смешаны факты протокола, адреса окна настроек, семейные ключи и
перечисления одной семьи, а часть имён вводит в заблуждение. Обратная совместимость не нужна, а
версия 0.16.0 ещё не выпущена, поэтому всё это делается в ней же, без отдельного выпуска.

Что не так сейчас:

- `FAMILY_10IOAXX_KEY` — ключ одной семьи в общем модуле; у RYR такой ключ лежит в пакете семьи.
- `HOLDING_OUTPUTS`/`HOLDING_INPUTS` — это маски, а не «holding-выходы»; после появления 25IO с его
  `0x0070`/`0x00C0` имена читаются неверно.
- `COIL_OUTPUT_START` — регистр команд 25IO и RYR не катушка; имя путает набор команд с катушками.
- `BAUDRATES` и `BAUDRATE_CODES` — обе таблицы, но направление не названо: одна код → скорость,
  другая скорость → код.
- `HOLDING_SETTINGS_*`, `HOLDING_PRODUCT_ID` и соседние — это окно сервисного блока, а не случайные
  holding-регистры; префикс `HOLDING_` не несёт смысла.
- `MAX_RETURN_TIME_LIMIT` ограничивает шаги, а не время; `MAX_REGISTER_VALUE` — это слово;
  `SIGN_BIT` — знаковый бит слова.
- `MAX_RETURN_TIME_MS` — устаревший псевдоним, оставшийся от старого имени.
- `TemperatureUnit` и `TemperatureResolution` — перечисления одной семьи в общем модуле.
- `CorrectionKind` и `ResetStyle` — факты семейства, а лежат в модуле протокола.
- Каждая из девяти семей дублирует `WORD_MAX = 0xFFFF` и функцию `_word`, хотя в библиотеке уже есть
  `values.register_word` с той же проверкой.

### Предел задержки ответа — факт семейства, а не общая константа

Регистр задержки у семейств разный: 25 шагов по 40 мс у RYR, N4AIA, N43VD04 и R4D7G04, 255 шагов по
1 мс у 10IOAXX и 25IO, 1000 шагов по 1 мс у N4VIA02, PT21A01, PTDNC04 и PWM8A04. Общая константа
`MAX_RETURN_TIME_STEPS = 255` и значение по умолчанию в `DeviceFamily` делают вид, что предел один:

- семейство, забывшее объявить предел, молча получает 255 шагов;
- `family_n4aia` и `family_pwm8a04` объявляют свои пределы (25 и 1000) в `components.py`, то есть
  карта регистров отвечает за факт семейства;
- `family_n4via02` держит локальную `MAX_RETURN_TIME_MS = 1000` — имя говорит «миллисекунды», хотя
  значение считает шаги;
- проверка значения в компонентах семейства ограничена пределом семейства, а не словом, поэтому
  один и тот же регистр проверяется в двух местах по-разному.

## What Changes

- Переименовать константы так, чтобы имя называло регистр, направление и единицу.
- Убрать устаревшие `MAX_RETURN_TIME_MS` и общую `MAX_RETURN_TIME_STEPS`.
- Сделать `DeviceFamily.max_return_time_steps` обязательным: каждое семейство объявляет свой предел
  в своём `const.py`, а компоненты проверяют только то, что значение — слово.
- Перенести семейные ключи и перечисления в пакеты семейств; `CorrectionKind` и `ResetStyle` — в
  `families/base.py`. Публичные перечисления остаются доступны из корня пакета.
- Назвать файл констант семейства `const.py` — как в корне библиотеки; `family_ryr/constants.py`
  переименовать туда же.
- Заменить девять локальных `WORD_MAX` и `_word` на `MAX_WORD` и `values.register_word`.

Таблица переименований:

| Было | Стало |
|---|---|
| `BAUDRATES` (код → скорость) | `BAUDRATE_BY_CODE` |
| `BAUDRATE_CODES` (скорость → код) | `CODE_BY_BAUDRATE` |
| `HOLDING_SETTINGS_START` | `SETTINGS_START` |
| `HOLDING_SETTINGS_COUNT` | `SETTINGS_COUNT` |
| `HOLDING_PRODUCT_ID` | `SETTINGS_PRODUCT_ID` |
| `HOLDING_AUTO_REPORT` | `SETTINGS_AUTO_REPORT` |
| `HOLDING_RELATION` | `SETTINGS_RELATION` |
| `HOLDING_FACTORY_RESET` | `SETTINGS_FACTORY_RESET` |
| `HOLDING_RETURN_TIME` | `SETTINGS_RETURN_TIME` |
| `HOLDING_ADDRESS` | `SETTINGS_ADDRESS` |
| `HOLDING_BAUDRATE` | `SETTINGS_BAUDRATE` |
| `HOLDING_PARITY` | `SETTINGS_PARITY` |
| `HOLDING_OUTPUTS` | `OUTPUT_MASK_REGISTER` |
| `HOLDING_INPUTS` | `INPUT_MASK_REGISTER` |
| `COIL_OUTPUT_START` | `OUTPUT_REGISTER_START` |
| `MAX_RETURN_TIME_LIMIT` | `MAX_RETURN_TIME_STEPS_LIMIT` |
| `MAX_REGISTER_VALUE` | `MAX_WORD` |
| `SIGN_BIT` | `WORD_SIGN_BIT` |
| `MAX_RETURN_TIME_STEPS` | удалено: предел объявляет семейство |
| `MAX_RETURN_TIME_MS` | удалено: устаревший псевдоним |

Переносы:

| Было | Стало |
|---|---|
| `FAMILY_10IOAXX_KEY` в `const.py` | `families/family_10ioaxx/const.py` |
| `TemperatureUnit` в `const.py` | `families/family_pt21a01/const.py` |
| `TemperatureResolution` в `const.py` | `families/family_ptdnc04/const.py` |
| `CorrectionKind` в `const.py` | `families/base.py` |
| `ResetStyle` в `const.py` | `families/base.py` |
| `family_ryr/constants.py` | `family_ryr/const.py` |

## Impact

- Ломающее изменение публичных имён, но в рамках ещё не выпущенной 0.16.0: отдельного выпуска нет.
- Интеграция импортирует перечисления из корня пакета и продолжит работать без правок; константы
  вида `HOLDING_*` и пределы задержки она не использует.
- Затронутые корни: только библиотека. Поведение протокола не меняется: предел задержки у каждого
  семейства остаётся тем же, что записан в `docs/*/DEVICE-FACTS.md`.
- Откуда правило: разбор 25IO и сверка пределов задержки с `DEVICE-FACTS.md` показали, что общая
  константа и значение по умолчанию скрывают разницу между семействами.
