# Tasks

## 1. Семейство и тесты

- [x] 1.1 `families/family_r4d7g04/family.py`: `reset_style=ResetStyle.SPEED_CODE`, `reset_code=8`,
      `reset_unit_id=None`.
- [x] 1.2 `families/family_r4d7g04/components.py`: валидатор `baudrate_code` принимает 0–8 (8 — сброс);
      публичный выбор скорости по-прежнему ограничен объявленными 1200–115200.
- [x] 1.3 Тесты: уходит `unit 06 00 FE 00 08`, настроек после сброса не читают, кадра на `0xFF` нет,
      `reset_unit` принимается и не влияет на кадр, коэффициенты коррекции сохраняются.
- [x] 1.4 Обновить `docs/r4d7g04/DEVICE-FACTS.md` §11, `README.md` и `CHANGELOG.md`.
- [x] 1.5 Прогнать `ruff`, `mypy`, `pytest --cov`, `openspec validate --strict`.

## Workflow follow-up

- Заархивировать change после ревью.
