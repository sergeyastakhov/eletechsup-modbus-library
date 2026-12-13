## Context

0.14.0 свёл настройки в один блок. Параметры связи объявлены типизированными свойствами и сеттерами,
но настройки, которые есть не у всех семейств, решены двумя неявными способами. Поля без сеттера
(`temperature_unit`, `resolution`, `timeout`) пишутся строкой через `write(field, value)`, и имя поля
существует независимо в библиотеке и в интеграции. Поля, которые есть не у всех (`relation`, периоды
автоотчёта), объявлены в базовом классе и отказывают `UnsupportedOperationError`, поэтому интеграция
узнаёт о возможности по исключению или по составу прочитанных полей, а не по типу блока.

Цель — заменить оба способа явным объявлением: тип блока говорит, какие настройки у семейства есть, а
значение настройки доступно свойством и сеттером.

## Facts: settings fields per family

| Семейство | address | baud | parity | return time | auto-report | relation | reset | свои настройки |
|---|---|---|---|---|---|---|---|---|
| 10ioaxx | п | п | п | п | п | п | п | — |
| r4d7g04 | п | п | п | п | п + ai/di | п | п | — |
| pt21a01 | п | п | п | п | п | — | п | `temperature_unit` |
| ptdnc04 | п | п | п | п | п | — | п | `resolution`, `timeout` |
| n4aia | п | п | п | п | п | — | п | — |
| n4via02 | п | п | п | п | п | — | п | — |
| pta9b01 | п | п | — | — | п | — | код скорости 5 | — |
| pta9b01_clone | п | п | — | — | п | — | нет | — |
| n43vd04 | п | п | — | п | — | — | п | — |
| pwm8a04 | п | п | п | п | — | — | п | — |
| ryr | переключатели | переключатели | п | п | — | — | п | — |

«п» — поле есть и writable. Пустая клетка — поля в карте нет. Резервные слова PTDNC04 и Product ID в
таблицу не входят: первые не настройки, второй только читается.

## Decision: базовый класс и наследники по возможностям

```
SettingsBlock                    опрос окна, подтверждение чтением, raw(), product_id
│                                address + set_address, baudrate/parity + set_link,
│                                return_time_ms + set_return_time, factory_reset
├── AutoReportSettingsBlock      auto_report_seconds + set_auto_report
│   └── DualAutoReportSettingsBlock   auto_report_ai/di_seconds + set_auto_report_ai/di
└── RelationSettingsBlock        relation + set_relation
```

Классы семейств добавляют только то, чего нет в базовых:

| Семейство | Класс |
|---|---|
| 10ioaxx | `IOAXXSettingsBlock(RelationSettingsBlock, AutoReportSettingsBlock)` |
| r4d7g04 | `R4D7G04SettingsBlock(RelationSettingsBlock, DualAutoReportSettingsBlock)` |
| pt21a01 | `PT21A01SettingsBlock(AutoReportSettingsBlock)` + `temperature_unit` |
| ptdnc04 | `PTDNC04SettingsBlock(AutoReportSettingsBlock)` + `resolution`, `timeout` |
| n4aia, n4via02, pta9b01, pta9b01_clone | `AutoReportSettingsBlock` |
| n43vd04, pwm8a04, ryr | `SettingsBlock` |

Наследование от двух классов возможно, потому что у `RelationSettingsBlock` и
`AutoReportSettingsBlock` общий предок `SettingsBlock` и они не переопределяют одни и те же имена:
MRO даёт `IOAXXSettingsBlock → RelationSettingsBlock → AutoReportSettingsBlock → SettingsBlock`.

Базовые классы живут в `blocks.py`, семейные — в `families/family_X/blocks.py`, рядом с
`RyrDigitalBlock`. Семейный пакет реэкспортирует свой класс.

## Decision: сборка выбирает класс

Сборка семейства создаёт блок настроек своего класса, поэтому `device.settings` имеет фактический тип
семейства, а не базовый:

```python
# families/family_ptdnc04/layout.py
settings = PTDNC04SettingsBlock(unit, profile, PTDNC04Settings(unit))

# families/family_10ioaxx/layout.py
settings = IOAXXSettingsBlock(unit, profile, IOAXXSettings(unit))

# families/family_n4aia/layout.py
settings = AutoReportSettingsBlock(unit, profile, N4AIASettings(unit))
```

Реестра «семейство → класс» нет: выбор виден в сборке, как и остальные блоки.

## Decision: интеграция проверяет тип

```python
settings = device.settings  # SettingsBlock | None
if isinstance(settings, PTDNC04SettingsBlock):
    assert settings.resolution in (0, 1)
    await settings.set_resolution(1)
    await settings.set_timeout(30)
```

Состав сущностей настроек становится статическим: он следует из типа блока, а не из того, какие поля
ответились при первом чтении. Это снимает из миграции интеграции правило «прочитали окно — один раз
перезагрузились».

## Decision: `write(field, value)` удаляется

Метод появился в 0.14.0 как обходной путь для трёх полей и в выпущенный релиз не попал: `v0.14.0` не
опубликован, а интеграция закреплена на 0.12.0. Поэтому строковая запись удаляется сразу, без периода
устаревания; её требование снимается этим изменением. Если к моменту реализации тег `v0.14.0` уже
опубликован, изменение выходит как 0.15.0, а `write` удаляется в нём же — потребителей у метода нет.

`raw(field)` остаётся, но его назначение сужается до диагностики: дамп окна и значения, для которых
типизированного свойства не будет (резервные слова). Записывать через `raw` нельзя.

`product_id` остаётся в базовом классе свойством только для чтения: он не настройка, а факт
устройства, и участвует в поиске профиля.

## Residual refusals

Часть отказов остаётся, но они задаются фактами семейства, а не отсутствием поля в рантайме:

| Отказ | Чем задан |
|---|---|
| `set_address` у RYR | `address_writable = False`, адрес на переключателях |
| `set_link(baudrate=...)` у RYR | `baudrate_writable = False` |
| `set_link(parity=...)` у n43vd04, pta9b01, pta9b01_clone | `parity_codes` пуст, регистра чётности нет |
| `set_return_time` у pta9b01 и клона | в компактной карте нет регистра задержки |
| `factory_reset` у клона | `reset_style = NONE` |

Это те же случаи, что и сегодня, с теми же `UnsupportedOperationError`; они перечислены здесь, чтобы
ревизия видела: иерархия убирает неявность полей настроек, но не отменяет аппаратных ограничений.

## Risks

- **Двойное наследование.** Два миксина с общим предком работают, пока они не переопределяют одни и
  те же имена. Правило записывается в докстринг базовых классов; тест проверяет MRO у
  `IOAXXSettingsBlock` и `R4D7G04SettingsBlock`.
- **`isinstance` связывает интеграцию с классом семейства.** Это и есть цель, но при переносе
  семейства в другой класс интеграция должна обновиться; забыть об этом поможет тест интеграции на
  состав сущностей.
- **Смена типа `device.settings`** ломает код, который обращался к методам, переехавшим в наследника
  (`set_auto_report`, `set_relation`). Внутри библиотеки это ловят тесты; снаружи потребителей нет,
  кроме интеграции, которая ещё не мигрирована.

## Migration Plan

1. Разнести `blocks.py`: базовый `SettingsBlock` без `auto_report`/`relation`/`ai`/`di`, новые
   `AutoReportSettingsBlock`, `DualAutoReportSettingsBlock`, `RelationSettingsBlock`.
2. Добавить семейные классы и их сборку; удалить `write(field, value)`.
3. Переписать тесты настроек: сейчас они вызывают `set_auto_report`/`set_relation` у семейств без этих
   полей и ждут `UnsupportedOperationError` — эти тесты становятся проверками типа блока.
4. Обновить README (раздел про настройки), `docs/FAMILIES.md`, CHANGELOG и версию.
5. После выпуска пересмотреть change интеграции `migrate-eletechsup-block-api`: заменить
   `settings.write(...)` на типизированные сеттеры и статический состав сущностей.

## Open Questions

- Выпускать как 0.14.0 (если тег не опубликован) или 0.15.0 — решается в момент реализации по факту
  публикации.
- Нужен ли `SettingsBlock.raw()` в публичном API после сужения до диагностики, или достаточно
  `async_read_raw()` блока? Предложение оставляет `raw` для полей, у которых нет свойства.
