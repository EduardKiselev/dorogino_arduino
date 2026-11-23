# AGENTS.md — dorogino_arduino

Прошивки ESP32/Arduino и локальные серверы для датчиков завода (температура/влажность, глубина шликера, влажность форм, такты оборудования, ветер).

## Структура (папка = отдельная прошивка)
`bme-display-v3`, `esp32-bme-display-v2`, `esp32-bme-nodisplay`, `esp32_depth_monitor`, `esp32_ky-iic-3v3_pressure`, `esp32_mosturemeter`, `esp32_fs3000-wind`, `esp32_controller_no_display`, `esp32_temperature`, `unor4_depth_monitor`, `taktometer`, `universal_arduino`, `telega` (+ `telega/localserver` — Flask+PySide6+pyserial), `echo-server` (Flask в Docker).

## Правила
- Креды Wi-Fi/сервера — в `secrets.h`, которого нет в git; в репозитории — `secrets.example.h`.
- Пин-аут и плату фиксировать комментарием в шапке скетча.
- В `loop()` без длинных `delay()`; сеть — с таймаутом и повтором, при обрыве — буфер и досылка.
- Формат JSON и эндпоинт согласованы с приёмником (`dorogino_main`, `dorogino_humidity`) — менять только вместе с ним.
- Сборка: Arduino IDE или `arduino-cli` (конфиг `~/.arduino15`); PlatformIO не используется.
- Локальные серверы: `python -m venv`, `pip install -r requirements.txt`, порт по умолчанию не менять.

## Проверка
Прошивка → serial-лог 115200 → HTTP-ответ сервера (`curl`), затем запись в БД на стороне сервера.

## Не коммитить
`secrets.h`, `.venv/`, `build/`, `*.bin`, логи.