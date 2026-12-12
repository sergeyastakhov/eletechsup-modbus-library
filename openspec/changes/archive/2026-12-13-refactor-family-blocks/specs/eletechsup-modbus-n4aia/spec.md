# Spec Delta

## MODIFIED Requirements

### Requirement: Настройки читаются двумя окнами

Блок настроек SHALL читаться окнами `0x00F6–0x00F7` (автоотчёт и Product ID) и
`0x00FB–0x00FF` (сброс, задержка, адрес, скорость, чётность). Запрос через промежуток
`0x00F8–0x00FA` MUST NOT отправляться. Связи входов и выходов у семейства нет, поэтому
`relation` SHALL быть `None`.

#### Scenario: Чтение настроек

- **WHEN** вызывающий код опрашивает настройки N4AIA08
- **THEN** уходят два запроса: `0x00F6`×2 и `0x00FB`×5, а `relation` равно `None`

#### Scenario: Product ID

- **WHEN** регистр `0x00F7` содержит 2508
- **THEN** `device.settings.product_id` равно 2508, а поиск профиля внутри `n4aia` находит `N4AIA08`
