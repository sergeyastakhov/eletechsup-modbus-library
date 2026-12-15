## Context

`write_register(0x00FC, 26)` на медленной прошивке физически сбрасывает регистр в 0 и отвечает
эхом 0. Транспорт `tmodbus` сверяет эхо с записанным значением и бросает `ModbusProtocolError`
(`Expected response to match request`), поэтому прежний код не доходил до чтения результата.
В файле диагностики 0.8.2 это видно как `last_error`, `firmware` отсутствует, настройки не
прочитаны.

## Goals / Non-Goals

- Goal: медленная прошивка определяется несмотря на ошибку несовпадения эха при записи 26.
- Goal: исходное значение `0x00FC` восстанавливается и проверяется чтением, в том числе после
  этой ошибки.
- Goal: прочие ошибки обмена не скрываются; протокол и шаги задержки не меняются.
- Non-Goal: менять `modbus-connection`/`tmodbus` или способ записи регистров.

## Decisions

В `IOAXXSettingsBlock.async_detect_firmware` запись 26 выполняется так:

```python
try:
    await self._unit.write_register(SETTINGS_RETURN_TIME, probe)
except ModbusProtocolError:
    # The slow firmware answers the write with 0; the transport rejects the
    # echo mismatch, but the register was already changed. The readback decides.
    pass
stored = (await self._unit.read_holding_registers(SETTINGS_RETURN_TIME, 1))[0]
```

Дальше без изменений: `26` — `fast`, `0` — `slow`, иное — `ValueNotStoredError`. `finally`
записывает исходное значение и проверяет его чтением при любом исходе. Другие исключения
(`ModbusTimeoutError`, `ModbusConnectionError` и т. п.) не перехватываются и пробрасываются;
`finally` всё равно пытается вернуть исходное значение. Если исходное значение было выше 25,
записи нет и перехватывать нечего.

Тесты:

- `slow_on_probe` в `test_10ioaxx_firmware.py` после записи 26 выставляет 0 и бросает
  `ModbusProtocolError("Expected response to match request")`; медленные сценарии используют эту
  модель;
- отдельный тест: ошибка несовпадения эха не мешает определить `slow` и восстановить исходное
  значение;
- ошибка записи другого типа (таймаут) пробрасывается, исходное значение всё равно восстанавливается;
- быстрая прошивка и остальные тесты остаются без изменений.

`docs/10ioaxx/DEVICE-FACTS.md` дополняется: медленная прошивка может ответить на запись 26 эхом 0,
транспорт считает это ошибкой эха, библиотека определяет вариант по чтению. `CHANGELOG.md`
получает запись **0.18.2**; `pyproject.toml` и `__version__` → 0.18.2. Интеграция в change
`adopt-library-0-18-2` поднимает пин и выпускает 0.8.3.

## Risks / Trade-offs

- **[Перехват `ModbusProtocolError` вокруг одной записи]** — ошибка протокола другой природы тоже
  попадёт в перехват, но следующее чтение `0x00FC` и проверка восстановления решают, можно ли
  продолжить; при неожиданном значении — `ValueNotStoredError`.
- **[Регистр уже изменён до ошибки]** — это именно поведение медленной прошивки; восстановление в
  `finally` возвращает исходное значение и проверяет его.
