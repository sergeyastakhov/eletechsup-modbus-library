# Tasks

## 1. Иллюстрации

- [x] 1.1 Сделать уменьшенные WebP-копии (не больше 260×200 px) существующих изображений семейств и положить в `docs/images/`: `10ioaxx`, `25io`, `ryr`, `r4d7g04`, `n4aia`, `n4via02`, `n43vd04`, `pwm8a04`, `pt21a01`, `ptdnc04`, `pta9b01`, `pta9b01-clone`. Проверка: размеры и вес файлов, визуальный просмотр.
- [x] 1.2 Если нужен новый общий каталог `docs/images/`, упомянуть его в `docs/README.md` в описании раскладки. Проверка: `check_text.py`.

## 2. README

- [x] 2.1 Переписать `README.md`: описание, возможности, поддерживаемые семейства с картинками и краткими описаниями, установка с границей зависимости, один короткий пример, ссылки на документацию и changelog, разработка, лицензия. Убрать таблицу всех моделей, протокольные заметки и длинные примеры. Проверка: чтение глазами, все 12 семейств на месте, ни одного относительного URL.
- [x] 2.2 Ссылки на картинки — абсолютные `https://raw.githubusercontent.com/.../main/docs/images/...`. Проверка: `scripts/check_readme_links.py`.

## 3. Версия и выпуск

- [x] 3.1 Версия 0.17.1 в `pyproject.toml` и `__init__.py`, запись в `CHANGELOG.md`. Проверка: `tests/test_packaging.py`, `scripts/read_version.py --tag v0.17.1`.

## 4. Проверки

- [x] 4.1 `scripts/check_readme_links.py`, `scripts/check_text.py --working-tree`, `pytest`, `ruff format --check`, `ruff check`, `mypy --strict`. Проверка: отчёт в конце задачи.
