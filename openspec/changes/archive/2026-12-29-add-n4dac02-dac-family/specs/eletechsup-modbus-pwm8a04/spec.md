# Spec Delta

## MODIFIED Requirements

### Requirement: Уставки не сохраняются при потере питания

Семейство SHALL объявлять `setpoints_volatile = True`. Объект устройства MUST NOT кэшировать частоту и
скважность между переподключениями: до первого опроса `device.pwm_outputs.outputs[i].frequency` и
`.duty` возвращают `None`. После включения питания устройство генерирует 1000 Гц и 50 % на всех
каналах, поэтому вызывающий код SHALL записывать уставки заново.

#### Scenario: Флаг семейства

- **WHEN** запрашивается описание семейства `pwm8a04`
- **THEN** `setpoints_volatile` равно `True`, а у семейств без ШИМ — `False`

#### Scenario: Новый объект до опроса

- **WHEN** объект PWM8A04 создан, но опрос ещё не выполнялся
- **THEN** `device.pwm_outputs.outputs[i].frequency` и `.duty` возвращают `None`, а не значения по умолчанию
