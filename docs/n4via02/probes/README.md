# Скрипты живой проверки N4VIA02

Говорят с модулем напрямую по RS485 через pyserial, без Home Assistant и без `modbus-connection`: так
видны голые кадры и тайминги. База — `probe.py` (`Link`, `crc16`, `frame`, `Result`, `show`), пауза
между кадрами 5 мс, окно тишины 40 мс, проверка CRC и адреса отвечающего.

Порт по умолчанию — COM6, 9600 8N1, адрес 1.

| Скрипт | Что делает | Пишет в модуль |
|---|---|---|
| `probe.py` | заводские настройки `0x00FA`–`0x00FF`, ток и напряжение обоих каналов, регистры коррекции, адрес через `FF` | нет |
| `probe_link.py` | перебор скорость × чётность, чтобы найти модуль после смены настроек линии | нет |
| `probe_map.py` | карта регистров, дырки между блоками, счётчики чтения (E04), функции FC01/02/04; `--scan` читает все 256 адресов подряд | нет |
| `probe_power_on.py` | E01: подаёт питание через DP832, замеряет время до первого ответа, снимает заводские значения | нет (включает и гасит выход БП) |

Ни один скрипт пока не пишет в устройство: это первая сессия плана, опыты E01–E05 читающие. Скрипты,
которые будут писать (адрес, скорость, коррекция), появятся отдельно и с восстановлением состояния.

## Запуск

Нужен Python 3.14 с `pyserial` — рабочий интерпретатор
`D:\AI\HomeAssistantDev\.scratch\venv\Scripts\python.exe`. Запускать из этой папки: скрипты импортируют
друг друга.

```
D:\AI\HomeAssistantDev\.scratch\venv\Scripts\python.exe probe_link.py COM6
D:\AI\HomeAssistantDev\.scratch\venv\Scripts\python.exe probe.py COM6
D:\AI\HomeAssistantDev\.scratch\venv\Scripts\python.exe probe_map.py COM6
```

`probe_power_on.py` управляет DP832 по адресу `192.168.1.90`; без стенда его запускать нельзя.

```
D:\AI\HomeAssistantDev\.scratch\venv\Scripts\python.exe probe_power_on.py COM6 --channel 2
```

Если питание подаётся не с CH2, канал задаётся флагом `--channel`; путь к скриптам стенда — флагом
`--bench-scripts` или переменной `LAB_BENCH_SCRIPTS`.
