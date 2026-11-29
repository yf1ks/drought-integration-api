# Drought Integration API

Публичное описание того, **как внешние системы обращаются к программе Drought** — станции мониторинга засухи
на базе датчиков Arduino. Здесь только форматы запросов, ответов и событий и короткие примеры. Исходного кода
программы в этом репозитории нет.

Подходит для: агродронов и их наземных станций, контроллеров полива, систем учёта и финансов, BI-панелей,
Home Assistant / Node-RED, собственных скриптов.

* Версия API: **1.0** (программа Drought 1.8 и новее)
* Формат: JSON, UTF-8
* Описание в формате OpenAPI 3.0: [`openapi.yaml`](openapi.yaml)
* Примеры: [`examples/`](examples)

---

## 1. Как включить

В программе Drought (вход администратора или эксперта): раздел **«Автоматизация»** →
**«Открытый API программы»** → включить → «Сохранить». Там же — **токен доступа** и порт (по умолчанию `8765`).

* По умолчанию API доступен только на этом компьютере: `http://127.0.0.1:8765/api/v1`.
* Для дрона или контроллера в той же сети включите «Доступ из локальной сети» и обращайтесь по IP компьютера:
  `http://192.168.1.20:8765/api/v1`. Разрешите порт в брандмауэре Windows только для частной сети.
* Не открывайте порт в интернет. Для удалённых систем используйте вебхуки (раздел 4) или VPN.

## 2. Авторизация

Каждый запрос (кроме `/health`) — с токеном из раздела «Автоматизация»:

```http
Authorization: Bearer drt_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

или `X-API-Key: drt_...`. Неверный или старый токен → `401 {"error": "unauthorized"}`.
Кнопка «Новый токен» сразу отключает старый.

## 3. Запросы

| Метод | Путь | Что делает |
|---|---|---|
| GET | `/api/v1/health` | Проверка связи (без токена) |
| GET | `/api/v1/sensors` | Все датчики: состояние, координаты, последние значения, идёт ли дождь |
| GET | `/api/v1/sensors/{id}` | Один датчик |
| GET | `/api/v1/sensors/{id}/history?hours=24` | История (1–2160 ч; длинные периоды — средние по 1 или 10 мин) |
| GET | `/api/v1/sensors/{id}/analysis?crop=potato` | Аналитика: прогноз влажности и засоления, культуры, N/P/K, требования культуры и советы (`crop_plan`), рынок (`market`), **доказательства и достоверность** |
| GET | `/api/v1/sensors/{id}/irrigation` | План полива на 7 дней: когда и сколько мм (водный баланс FAO-56) |
| GET | `/api/v1/sensors/{id}/journal?days=30` | Журнал работ: полив, удобрения, посев, обработки, уборка |
| POST | `/api/v1/sensors/{id}/journal` | Добавить запись: `{"kind": "irrigation", "amount": 20}` (контроллер полива сообщает о поливе) |
| POST | `/api/v1/sensors/{id}/measure` | Попросить измерить все показатели сейчас (`202`) |
| GET | `/api/v1/events?limit=50` | Последние уведомления программы |
| POST | `/api/v1/events` | Сообщить программе о событии внешней системы (миссия дрона выполнена и т. п.) |

### Пример: датчики

```bash
curl -H "Authorization: Bearer $DROUGHT_TOKEN" http://127.0.0.1:8765/api/v1/sensors
```

```json
{
  "sensors": [
    {
      "id": "arduino-1", "name": "Поле у реки", "kind": "real", "is_test": false, "enabled": true,
      "lat": 44.85, "lon": 65.48, "status": "warn", "raining": false,
      "measured_at": "2026-11-29T14:05:10",
      "values": {"temperature": 31.2, "humidity": 33.0, "water": 280, "water_percent": 28.0,
                 "salinity": 6.1, "ph": 8.1, "n": 12, "p": 27, "k": 296}
    }
  ]
}
```

Поля значений:

| Поле | Единица | Смысл |
|---|---|---|
| `temperature` | °C | температура воздуха |
| `humidity` | % | влажность воздуха |
| `water` | 0–1000 | влажность почвы по шкале датчика (0 — сухо) |
| `water_percent` | % | то же в процентах шкалы |
| `salinity` | дСм/м | засолённость (EC), если есть датчик |
| `ph` | — | кислотность, если есть датчик |
| `n`, `p`, `k` | мг/кг | азот, фосфор, калий, если есть датчики |

`status`: `ok` — норма, `warn` — один признак засухи, `danger` — несколько признаков. `null` — нет данных.
Показатели обновляются с разной частотой (температура — раз в 5 с, pH и N/P/K — раз в сутки, во время дождя
чаще); значение между измерениями — последнее измеренное.

### Пример: сообщить о выполненной миссии

```bash
curl -X POST -H "Authorization: Bearer $DROUGHT_TOKEN" -H "Content-Type: application/json" \
     -d '{"source": "Агродрон AD-2", "text": "Полив у датчика arduino-1 выполнен, 12 л", "sensor_id": "arduino-1"}' \
     http://127.0.0.1:8765/api/v1/events
```

Поля: `text` (обязательно, до 300 символов), `source`, `sensor_id`, `level` (`info` | `warning` | `critical`).
Сообщение появится в уведомлениях программы.

## 4. Вебхуки: программа сама сообщает о событиях

Раздел «Автоматизация» → «Вебхуки»: адрес вашего сервера, секрет и нужные события. Программа отправляет
`POST` с JSON. Одно и то же событие по одному датчику — не чаще паузы уведомлений (по умолчанию 10 минут).
При ошибке связи — одна повторная попытка.

| Событие | Когда | `suggested_action` |
|---|---|---|
| `soil.dry` | влажность почвы опустилась ниже порога «сухо» | `irrigate` |
| `drought.danger` | состояние «засуха» (несколько признаков) | `irrigate` |
| `drought.warning` | состояние «внимание» | `inspect` |
| `status.ok` | датчик снова в норме | `none` |
| `rain.start` | начался дождь или полив (резкий рост влажности почвы, воздух > 92 %, или дождь по прогнозу) | `pause_irrigation` |
| `salinity.high` | засолённость ≥ 8 дСм/м | `leaching` |
| `sensor.offline` | датчик перестал передавать данные | `check_sensor` |
| `sensor.online` | датчик снова на связи | `none` |
| `irrigation.plan` | пользователь отправил план полива на неделю (кнопка в «Поле и работы»); `data.days` — по дням | `schedule_irrigation` |
| `journal.added` | новая запись в журнале работ (`data` — запись) | `none` |

Заголовки: `Content-Type: application/json`, `X-Drought-Event: soil.dry`,
`X-Drought-Signature: sha256=<hex>` (если задан секрет).

```json
{
  "event": "soil.dry",
  "title": "Почва сухая (влажность ниже порога)",
  "suggested_action": "irrigate",
  "time": "2026-11-29T14:05:12",
  "app": "Drought", "api": "1.0",
  "sensor": {"id": "arduino-1", "name": "Поле у реки", "is_test": false, "lat": 44.85, "lon": 65.48},
  "status": "warn",
  "values": {"temperature": 31.2, "humidity": 33.0, "water": 280, "salinity": 6.1, "ph": 8.1}
}
```

Ответьте `2xx`, если приняли. `is_test: true` — событие тестового датчика или кнопки «Отправить тестовое
событие»: реальную технику по нему запускать не нужно.

### Проверка подписи

Подпись — HMAC-SHA256 от **сырого тела запроса** с вашим секретом:

```python
import hashlib, hmac

def valid(secret: str, body: bytes, header: str) -> bool:
    expected = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header or "")
```

Полный пример приёмника — [`examples/webhook_receiver.py`](examples/webhook_receiver.py).

## 5. Агродрон: заявка на миссию

Готовая интеграция «Агродрон» (раздел «Автоматизация» → «Готовые интеграции»). При `soil.dry` или
`drought.danger` у датчика с координатами программа отправляет контроллеру дрона:

```json
{
  "type": "mission.request",
  "app": "Drought",
  "time": "2026-11-29T14:05:12",
  "action": "irrigate",
  "priority": "normal",
  "target": {"lat": 44.85, "lon": 65.48, "radius_m": 50},
  "reason": "Почва сухая (влажность ниже порога)",
  "sensor": {"id": "arduino-1", "name": "Поле у реки", "is_test": false, "lat": 44.85, "lon": 65.48},
  "values": {"temperature": 31.2, "humidity": 33.0, "water": 280, "salinity": 6.1, "ph": 8.1},
  "is_test": false
}
```

* `action`: `irrigate` (полив), `spray` (опрыскивание), `inspect` (облёт/съёмка) — выбирается в настройках.
* `priority`: `high` при `drought.danger`, иначе `normal`.
* Режим «Только уведомлять»: заявка не отправляется, программа показывает уведомление — решение за человеком.
* Решение о вылете всегда принимает контроллер дрона: проверьте погоду, ветер, заряд и зону полётов.
  После миссии сообщите программе через `POST /api/v1/events`.

## 6. Аналитика и доказательства

`GET /api/v1/sensors/{id}/analysis` — тот же формат, что у сайта ПочваМонитор
(`/api/station/sensor/{id}`): `completeness`, `values`, `weather`, `moisture`, `trend`, `crops`, `nutrients`,
`soil_tips`, `weather_tips` и блок **`evidence`**:

```json
"evidence": {
  "reliability": {"score": 72, "label": "mid", "title": "средняя",
                  "deductions": [{"points": 10, "text": "нет координат датчика — погода не по месту"}]},
  "findings": [{"topic": "crops", "level": "ok", "confidence": "mid",
                "text": "Лучше всего подходят: Ячмень 90, Сорго 88, Хлопчатник 81 (из 100)…",
                "refs": ["E1", "E5"], "check": "Сверьте с районированными сортами…"}],
  "items": [{"id": "E5", "kind": "method", "trust": "ref", "title": "Подбор культур", "text": "…",
             "sources": [{"title": "Ayers R. S., Westcot D. W. Water quality for agriculture — FAO 29…",
                          "url": "https://www.fao.org/3/t0234e/t0234e00.htm"}]}],
  "sources": [ … ]
}
```

Используйте `reliability.score` в автоматике: например, не запускайте технику по выводам с достоверностью
ниже 45 и по данным `is_test: true`.

### Культура и рынок

Параметр `crop` — ключ культуры (29): `potato`, `wheat`, `barley`, `maize`, `rice`, `cotton`, `sunflower`,
`soybean`, `sugar_beet`, `tomato`, `melon`, `onion`, `alfalfa`, `sorghum`, `carrot`, `cabbage`, `cucumber`, `pepper`,
`eggplant`, `garlic`, `beet`, `watermelon`, `pumpkin`, `bean`, `pea`, `apple`, `apricot`, `grape`, `strawberry`. Без параметра берётся культура, отмеченная
как посаженная у датчика. В ответе появляются:

* `crop_plan` — требования культуры по каждому показателю, оценка (`ok` / `warn` / `bad` / `none`), итоговый
  балл 0–100 и советы `fixes` (что сделать, самое важное — первым);
* `market` — выручка с 1 га на внутреннем рынке и по экспортному паритету, лучший рынок, рейтинг культур с учётом
  пригодности поля; у цен — дата и источник. Выручка валовая, без затрат.

### Поле: калибровка, полив, прибыль, журнал (версия 2.0)

* `calibration` — калибровка датчика влажности: способ (`none` / `two_point` / `gravimetric`), почва, точность,
  сколько баллов достоверности снимается (`deduction`);
* `irrigation` — план полива: `days[]` (`date`, `theta_start`, `theta_end`, `rain_mm`, `etc_mm`, `action` =
  `irrigate` / `skip_rain` / `none`, `mm`, `gross_mm`), `summary`, `threshold`, `total_mm`, `volume_m3` (если задана
  площадь поля);
* `profit` — прибыль по ценам и затратам пользователя: `revenue_per_ha`, `cost_per_ha`, `profit_per_ha`,
  `profit_total`, `breakeven_price`, `breakeven_yield`, `status` (`profit` / `loss` / `no_costs` / `no_price`);
* `journal_insights` — что видно по журналу и датчику (как полив поднял влажность и держит ли почва воду).

С сайта ПочваМонитор дополнительно приходят `neighbors` (сравнение с соседними полями), `lab` (лабораторный анализ),
`calendar` (заморозки и сроки сева), `subsidies` (господдержка).

## 7. Датчики Wi-Fi (ESP32) и LoRaWAN

Отдельный приёмник программы (не требует подписки и токена API — у каждого датчика свой ключ):

```
POST http://<IP компьютера>:8780/drought/v1/reading
X-Device-Token: dev_…
{"device": "esp32-1", "temperature": 24.5, "humidity": 41, "water": 420, "ph": 7.4}
```

* Wi-Fi: пример скетча — `examples/esp32_wifi_sensor.ino`;
* The Things Stack (TTN v3): Integrations → Webhooks → Uplink message на этот адрес, заголовок `X-Device-Token`;
  поля берутся из `uplink_message.decoded_payload`;
* ChirpStack v4: HTTP-интеграция, событие `up` — поля из `object`.

Ответы: `201` — принято, `401` — неверный ключ, `404` — неизвестное устройство, `422` — нет temperature, humidity
или water.

## 8. Home Assistant, Google Таблицы, SMS

* Home Assistant: программа пишет сущности `sensor.drought_<датчик>_temperature` (`_humidity`, `_water`,
  `_salinity`, `_ph`) через REST API (`POST /api/states/...`, долгоживущий токен) — раз в минуту;
* Google Таблицы: `examples/google_sheets_apps_script.gs` — веб-приложение Apps Script принимает
  `{"type": "daily" | "readings", "rows": [[…]]}`;
* SMS: адрес шлюза-шаблон с `{phone}` и `{text}` (например, Mobizon), дневной лимит SMS.

## 9. Ошибки

| Код | Тело | Что делать |
|---|---|---|
| 400 | `{"error": "…"}` | исправить запрос (например, тело не JSON, нет `text`) |
| 401 | `{"error": "unauthorized"}` | проверить токен |
| 404 | `{"error": "sensor_not_found"}` / `"not_found"` / `"no_data"` | проверить путь и id датчика |
| 500 | `{"error": "internal_error"}` | повторить позже |

## 10. Версии

Совместимые изменения (новые поля, события) — без смены версии: игнорируйте незнакомые поля. Несовместимые —
новый префикс `/api/v2`, старый будет работать минимум одну версию программы.

---

### Где опубликовано

Актуальная версия документации: https://github.com/yf1ks/drought-integration-api — кнопка «Документация API»
в разделе «Автоматизация» открывает её. Без интернета откройте эту папку (integration_api) рядом с программой.
