# Design

## Context

Десять семейств живут на одной модели: `Component` из `modbus_connection`, свой `Layout` с хуками,
плоский объект устройства и плоский профиль. Модель работала, пока подсистем было две; на ШИМ она
потребовала новых хуков, атрибутов и duck-typed протоколов. Мотивация — в `proposal.md`, требования —
в дельтах спецификаций.

Задача переделки: одна форма подсистемы и одна форма канала, без заглушек и без строковых имён, при
неизменном поведении на уровне кадров.

## Goals / Non-Goals

**Goals:**

- Блоки как единственная форма подсистемы и каналы как объекты.
- Один опрос вместо пяти методов; удаление `Layout`, трёх протоколов и 14 заглушек.
- Профиль без аппаратных вариантов; один валидатор регистрового значения.
- Сохранить карты регистров, коды, проверки и тексты ошибок без изменений.

**Non-Goals:**

- Менять набор кадров, адреса, коды и семантику ошибок.
- Добавлять семейства или возможности устройств.
- Править интеграцию `ha-eletechsup` — у неё своё изменение.
- Менять `modbus-connection`: `Component`, `repeating_group` и `ComponentGroup` используются как есть.

## Decisions

### Блок — единственная форма подсистемы

```python
class Block(ABC):
    name: ClassVar[str]
    def __init__(self, unit, profile, *components): ...
    async def async_update(self) -> None:      # один ComponentGroup на блок
    async def async_read_raw(self) -> Raw: ...
```

Блок собирается из компонентов и опирается на `ComponentGroup` из `modbus-connection`: он уже умеет
опросить несколько компонентов одним вызовом и разослать `notify`. Своих списков имён и своих
`async_poll` библиотека больше не держит.

| Блок | Компоненты | Запросов на опрос | Умеет |
|---|---|---|---|
| `digital` | маска выходов, маска входов | 1–2 | каналы выходов и входов, маски, запись канала и маски |
| `analog` | измерения, коррекции | 1 + 1 | каналы, значение, коррекция |
| `pwm` | частоты, скважности | 2 | каналы, частота, скважность |
| `settings` | служебный блок | 1 | адрес, скорость, чётность, задержка, сброс, автоотчёт, relation |
| `service` | недокументированный блок | 0 | только явное чтение для диагностики |

Набор кадров не меняется: те же окна, те же функции, тот же порядок. Проверяется тестами на события
чтения и записи, которые переносятся один к одному.

### Канал — объект, привязанный к блоку и индексу

```python
class Channel:
    block: Block
    index: int
    key: str
    terminal: str | None

class DigitalChannel(Channel):
    @property value(self) -> bool | None
    async def set(self, on: bool) -> None

class AnalogChannel(Channel):
    spec: AnalogChannelSpec
    @property value(self) -> float | None
    @property correction(self) -> int | None
    async def set_correction(self, value: int) -> None

class PwmChannel(Channel):
    spec: PwmChannelSpec
    @property frequency(self) -> int | None
    @property duty(self) -> int | None
    async def set_frequency(self, hertz: int) -> None
    async def set_duty(self, percent: int) -> None
```

Запись живёт на канале: интеграция получает канал и вызывает `await channel.set_duty(37)`, не зная,
какой блок и какой регистр за ним стоит. Блок остаётся владельцем кадра и проверки, канал — адресом
внутри блока.

```python
device = EletechsupDevice(unit, require_profile("PWM8A04"))
await device.async_update()
for channel in device.pwm.outputs:
    print(channel.terminal, channel.frequency, channel.duty)
await device.pwm.outputs[0].set_duty(37)
```

### Семейство собирает блоки

```python
def build(unit: ModbusUnit, profile: DeviceProfile) -> Blocks:
    return Blocks(
        pwm=PwmBlock(unit, profile, PWM8A04Frequencies(unit), PWM8A04Duties(unit)),
        settings=SettingsBlock(unit, profile, PWM8A04Settings(unit)),
    )
```

`DeviceFamily` хранит `build: Callable[[ModbusUnit, DeviceProfile], Blocks]` вместо класса раскладки.
`Blocks` — неизменяемый контейнер с пятью необязательными полями и методом `present()`, который
возвращает только существующие блоки.

`Layout` удаляется: это был ABC с шестью хуками и двумя методами записи, и каждый «немасковый» layout
был обязан объявить заглушки. Функция сборки выражает «что есть у семейства» напрямую.

### Один опрос

```python
await device.async_update()  # все блоки, которые есть
await device.async_update(device.analog)  # только выбранные
```

Устройство опрашивает блоки по порядку, собирает первую ошибку и поднимает её после того, как
опрошены остальные: одно мёртвое окно не скрывает значения соседних. Это то же поведение, что даёт
сегодняшний `async_poll` с `_raise_failed`.

`async_read_raw()` обходит те же блоки, поэтому список подсистем больше не дублируется.

### Настройки — один блок

`device.settings` отдаёт свойства `address`, `baudrate`, `parity`, `return_time_ms`, `relation`,
`auto_report_seconds`, `auto_report_ai_seconds`, `auto_report_di_seconds` и методы
`set_address`, `set_link(baudrate=None, parity=None)`, `set_return_time`, `set_relation`,
`set_auto_report*`, `factory_reset`.

`SettingsSnapshot` удаляется: он перечислял ровно те же поля, что теперь отдаёт блок, и был вторым
представлением одного состояния. Логика проверки записи (`_write_settings`, шаг задержки, коды
скорости и чётности, действия по перезапуску) переезжает из объекта устройства в блок без изменений.

### Коррекции — часть блока `analog`

Коррекция это свойство канала, а не отдельная подсистема. `correction_readback` из семейства решает,
читать ли обратно: у PT-семейств и N4VIA02 запись отправляется и не проверяется, у N43VD04, N4AIA и
R4D7G04 проверяется чтением.

### Цифровой блок и команды RYR

`device.digital.outputs` и `device.digital.inputs` — обычные кортежи каналов; `outputs_mask` и
`inputs_mask` — свойства блока; `set_outputs_mask(mask)` пишет маску и проверяет её. Один класс
`DigitalBlock` с параметрами (адреса масок, начало катушек, широкая ли маска) покрывает 10IOAXX,
R4D7G04 и RYR.

Кортежи каналов остаются обычными `tuple`: индекс за их пределами даёт стандартный `IndexError`, а не
своё исключение. `ChannelOutOfRangeError` остаётся там, где номер канала — аргумент операции
(`write_output`, `write_correction`, `write_frequency`, `send_command`), потому что это ошибка
значения, а не индекса.

Команды — общая операция, а не возможность отдельного семейства: `DOControlCommand` живёт на верхнем
уровне библиотеки, и перечисление знает вся линейка. Поэтому `send_command(channel, command,
delay_seconds=…)` объявлен на базовом `DigitalBlock` и отклоняет вызов через
`UnsupportedOperationError` до кадра; `RyrDigitalBlock` его переопределяет и отображает команды в коды
командных регистров. Это единственная заглушка, которую модель оставляет сознательно: у блока, который
существует, универсальная операция должна быть, иначе вызывающему коду пришлось бы проверять наличие
метода, а следующее семейство с командами (25IO) снова меняло бы базовый класс.

### Аппаратные варианты удаляются

Вариант хранился и проверялся, но ни одна раскладка его не читала: у PTDNC04 «PT100» и «PT1000»
объявляют одинаковые каналы и одинаковый разбор. Удаление поля `variants`, `ensure_variant` и
`UnknownVariantError` не меняет ни одного кадра; тип датчика остаётся делом документации и
интеграции.

### Спецификации каналов переименованы

`AnalogChannel` → `AnalogChannelSpec`, `PwmChannel` → `PwmChannelSpec`: имена без суффикса занимают
объекты каналов. `decode()` остаётся на спецификации аналогового канала.

### Один валидатор регистрового значения

`_word` скопирован в десяти пакетах дословно; он переезжает в `values.py` как
`register_word(value, *, minimum, maximum)`.

### Версия и совместимость

Версия `0.14.0`, изменение ломающее: `Layout`, `ensure_variant`, `SettingsSnapshot`,
`UnknownVariantError` и методы `async_update_*`/`async_set_*` удаляются без переходного слоя.
Интеграция переходит на новый API в своём изменении.

## Risks / Trade-offs

- **Большой дифф** → единственная защита — поведение на уровне кадров; тесты на события чтения и
  записи переносятся до переименований и служат эталоном.
- **Логика настроек — самое хрупкое место** (проверка записи чтением, шаг задержки, коды) → переезд
  без правок, отдельный шаг и отдельные тесты.
- **Интеграция ломается сразу** → её изменение готовится параллельно и ссылается на это.
- **Блоки могут потянуть лишние кадры**, если неаккуратно сложить компоненты в `ComponentGroup` →
  число запросов зафиксировано тестами по каждому семейству.
- **`service` у N4VIA02 остаётся особым блоком** → он не опрашивается и читается только явно; это
  документируется в его требовании.

## Migration Plan

1. Добавить `channels.py` и `blocks.py` с тестами на синтетическом семействе.
2. Переписать `device.py` на блоки, удалить `layouts.py` и три протокола.
3. Перевести десять семейств на `build()`, удалить классы раскладок.
4. Перенести логику настроек в `SettingsBlock`, удалить `SettingsSnapshot`.
5. Удалить варианты, переименовать спецификации каналов, вынести `register_word`.
6. Переписать тесты, README, `docs/FAMILIES.md`, CHANGELOG; поднять версию до `0.14.0`.

## Open Questions

- Нужен ли `service`-блок в публичном API или достаточно `async_read_raw` по явному списку адресов.
- Оставлять ли `device.profile` и `device.variant`; вариант удаляется, профиль остаётся.
