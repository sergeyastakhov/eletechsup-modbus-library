# Tasks

## 1. Перехват ошибки эха

- [x] 1.1 `families/family_10ioaxx/blocks.py`: обернуть запись 26 в перехват `ModbusProtocolError` и продолжить по чтению `0x00FC`; остальные ошибки пробрасывать; `finally` восстанавливает исходное значение. Проверка: медленная прошивка с эхом 0 определяется как `slow`.
- [x] 1.2 Тесты `tests/test_10ioaxx_firmware.py`: `slow_on_probe` бросает `ModbusProtocolError` после эха 0; отдельный тест на ошибку эха и на таймаут записи с восстановлением. Проверка: сценарии из спеки покрыты.
- [x] 1.3 `docs/10ioaxx/DEVICE-FACTS.md`: дополнить про эхо 0 и определение по чтению; `CHANGELOG.md`: запись 0.18.2; версия `pyproject.toml`/`__version__` → `0.18.2`. Проверка: `scripts/read_version.py --tag v0.18.2`.

## 2. Проверки

- [x] 2.1 `ruff format --check`, `ruff check`, `mypy src`, `pytest --cov`, `scripts/check_readme_links.py`, `scripts/check_text.py`, `openspec validate --all --strict`. Проверка: отчёт в конце задачи.
- [x] 2.2 Отдельный change интеграции `adopt-library-0-18-2` поднимает пин до 0.18.2 и выпускает 0.8.3. Проверка: интеграция не содержит старого пина.
