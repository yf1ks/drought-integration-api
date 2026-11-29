// Drought — датчик по Wi-Fi (ESP32). Отправляет показания программе Drought в локальной сети.
//
// 1. В программе: «Мои датчики» → «Добавить датчик Wi-Fi (ESP32) или LoRaWAN» → тип Wi-Fi, ID устройства
//    (например esp32-pole-1) → «Добавить». Программа покажет адрес приёмника и ключ датчика.
// 2. Впишите ниже Wi-Fi, адрес и ключ. Прошейте ESP32 (Arduino IDE, плата «ESP32 Dev Module»).
// 3. Компьютер с программой и ESP32 должны быть в одной сети; в брандмауэре Windows разрешите Drought
//    входящие подключения (порт 8780).
//
// Подключение (пример): DHT22 — GPIO 4; ёмкостный датчик влажности почвы — GPIO 34 (АЦП).
// Библиотеки: «DHT sensor library» (Adafruit). Остальное — в составе ядра ESP32.

#include <WiFi.h>
#include <HTTPClient.h>
#include <DHT.h>

const char* WIFI_SSID = "ВАША_СЕТЬ";
const char* WIFI_PASS = "ПАРОЛЬ_WIFI";
const char* DROUGHT_URL = "http://192.168.1.10:8780/drought/v1/reading";   // адрес из программы
const char* DEVICE_ID = "esp32-pole-1";                                    // как в программе
const char* DEVICE_TOKEN = "dev_...";                                      // ключ датчика из программы

const int DHT_PIN = 4;
const int SOIL_PIN = 34;
const int SOIL_DRY_ADC = 3200;   // показание АЦП в сухой почве (подберите для своего датчика)
const int SOIL_WET_ADC = 1300;   // в воде / очень влажной почве
const unsigned long EVERY_MS = 60UL * 1000;   // раз в минуту (программа сама решает, что сохранять)

DHT dht(DHT_PIN, DHT22);

int soilScale() {
  // шкала программы: 0 — сухо, 1000 — максимум (как у Arduino-версии)
  long raw = analogRead(SOIL_PIN);
  long v = map(raw, SOIL_DRY_ADC, SOIL_WET_ADC, 0, 1000);
  return constrain(v, 0, 1000);
}

void setup() {
  Serial.begin(115200);
  dht.begin();
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  while (WiFi.status() != WL_CONNECTED) { delay(500); Serial.print("."); }
  Serial.println("\nWi-Fi: " + WiFi.localIP().toString());
}

void loop() {
  float t = dht.readTemperature();
  float h = dht.readHumidity();
  if (isnan(t) || isnan(h)) { Serial.println("DHT: нет данных"); delay(5000); return; }
  String body = String("{\"device\":\"") + DEVICE_ID + "\",\"temperature\":" + String(t, 1) +
                ",\"humidity\":" + String(h, 0) + ",\"water\":" + soilScale() + "}";
  // необязательные поля: ,"salinity":1.2,"ph":7.4,"n":16,"p":15,"k":288
  if (WiFi.status() == WL_CONNECTED) {
    HTTPClient http;
    http.begin(DROUGHT_URL);
    http.addHeader("Content-Type", "application/json");
    http.addHeader("X-Device-Token", DEVICE_TOKEN);
    int code = http.POST(body);
    Serial.printf("POST %d %s\n", code, body.c_str());   // 201 — принято, 401 — неверный ключ
    http.end();
  } else {
    WiFi.reconnect();
  }
  delay(EVERY_MS);
}
