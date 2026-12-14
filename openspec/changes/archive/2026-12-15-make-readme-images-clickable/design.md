## Context

Миниатюры семейств лежат в `docs/images/` и показываются в README таблицей. Полноразмерные
фотографии уже есть в `docs/<family>/images/`. Ссылки «картинка → полноразмерный вариант» сейчас
нет.

## Goals / Non-Goals

- Goal: клик по миниатюре открывает полноразмерное изображение этого семейства.
- Goal: отображаемый размер в README не растёт: остаётся миниатюра.
- Non-Goal: менять сами миниатюры или переносить оригиналы.

## Decisions

### Миниатюра остаётся, ссылка ведёт на оригинал

В README используется обычная вложенная разметка Markdown:
`[![alt](thumbnail-url)](https://raw.githubusercontent.com/.../docs/<family>/images/<original>)`.
Миниатюра остаётся в `docs/images/`, оригинал — в каталоге семейства. Обе ссылки абсолютные.

Соответствие «семейство → оригинал»:

| Миниатюра | Полноразмерный оригинал |
|---|---|
| `docs/images/10ioaxx.webp` | `docs/10ioaxx/images/family-10ioaxx.webp` |
| `docs/images/25io.webp` | `docs/25io/images/family-25io.webp` |
| `docs/images/ryr.webp` | `docs/ryr/images/ryr-family.png` |
| `docs/images/r4d7g04.webp` | `docs/r4d7g04/images/R4D7G04.webp` |
| `docs/images/n4aia.webp` | `docs/n4aia/images/n4aia-family.webp` |
| `docs/images/n4via02.webp` | `docs/n4via02/images/n4via02-board-front.png` |
| `docs/images/n43vd04.webp` | `docs/n43vd04/images/n43vd04-board.png` |
| `docs/images/pwm8a04.webp` | `docs/pwm8a04/images/pwm8a04-variants.png` |
| `docs/images/pt21a01.webp` | `docs/pt21a01/images/PT21A01-PT22B01.webp` |
| `docs/images/ptdnc04.webp` | `docs/ptdnc04/images/PTDNC04.webp` |
| `docs/images/pta9b01.webp` | `docs/pta9b01/images/PTA9B01.webp` |
| `docs/images/pta9b01-clone.webp` | `docs/pta9b01/images/PTA9B01-clone.webp` |

### Версия не меняется

0.17.1 уже закоммичена в main, но тег ещё не создан, поэтому правка входит в тот же выпуск.
`pyproject.toml` и `__init__.py` остаются 0.17.1; в записи `CHANGELOG.md` для 0.17.1 добавляется
строка о кликабельных иллюстрациях.

## Risks / Trade-offs

- **[Вес страницы]** — ссылка на RYR-оригинал ведёт на PNG около 950 КБ, но он загружается только
  после клика; сама страница по-прежнему тянет миниатюры.
- **[Проверка ссылок]** — `check_readme_links.py` распознаёт вложенную разметку и проверяет
  миниатюру; полноразмерная ссылка абсолютная и не ломает проверку.
