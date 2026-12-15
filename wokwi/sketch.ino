// ESP32 - Sécurité domestique : PIR + HC-SR04 + DHT22 + MQ-2 (potentiomètre en simulation)
// Libs (libraries.txt) : PubSubClient, DHT sensor library, LiquidCrystal I2C, ArduinoJson
#include <WiFi.h>
#include <PubSubClient.h>
#include <DHT.h>
#include <LiquidCrystal_I2C.h>
#include <ArduinoJson.h>

#define PIN_PIR 27
#define PIN_TRIG 5
#define PIN_ECHO 18
#define PIN_DHT 15
#define PIN_GAS 34
#define PIN_BUZZER 26
#define PIN_LIGHT 25
#define GAS_LOCAL_LIMIT 3500   // sécurité locale : sirène même si le cloud/IA est HS

const char* WIFI_SSID = "Wokwi-GUEST";
const char* WIFI_PASS = "";
const char* MQTT_HOST = "broker.hivemq.com";
const String PREFIX   = "maison_x7k2";          // identique à ia/common.py

DHT dht(PIN_DHT, DHT22);
LiquidCrystal_I2C lcd(0x27, 16, 2);
WiFiClient wifi;
PubSubClient mqtt(wifi);
bool sirene = false;
unsigned long tSend = 0;
String ligne2 = "Init...";

float lireDistance() {
  digitalWrite(PIN_TRIG, LOW); delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH); delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);
  long us = pulseIn(PIN_ECHO, HIGH, 30000);
  return us ? us * 0.0343 / 2.0 : 400.0;       // 400 cm = rien détecté
}

void setSirene(bool on) {
  sirene = on;
  if (on) tone(PIN_BUZZER, 2000); else noTone(PIN_BUZZER);
}

void onMessage(char* topic, byte* payload, unsigned int len) {
  StaticJsonDocument<256> d;
  if (deserializeJson(d, payload, len)) return;
  String t(topic);
  if (t.endsWith("/commande")) {
    if (d.containsKey("sirene"))  setSirene(d["sirene"]);
    if (d.containsKey("lumiere")) digitalWrite(PIN_LIGHT, d["lumiere"] ? HIGH : LOW);
  } else if (t.endsWith("/analyse")) {
    ligne2 = String((const char*)d["label"]).substring(0, 11) + (d["alerte"] ? " !!" : "");
  }
}

void reconnect() {
  while (!mqtt.connected()) {
    if (mqtt.connect(("esp32-" + PREFIX).c_str())) {
      mqtt.subscribe((PREFIX + "/commande").c_str());
      mqtt.subscribe((PREFIX + "/analyse").c_str());
    } else delay(1000);
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_PIR, INPUT); pinMode(PIN_TRIG, OUTPUT); pinMode(PIN_ECHO, INPUT);
  pinMode(PIN_LIGHT, OUTPUT); pinMode(PIN_BUZZER, OUTPUT);
  dht.begin(); lcd.init(); lcd.backlight(); lcd.print("Connexion WiFi..");
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  while (WiFi.status() != WL_CONNECTED) delay(300);
  mqtt.setServer(MQTT_HOST, 1883); mqtt.setCallback(onMessage);
}

void loop() {
  if (!mqtt.connected()) reconnect();
  mqtt.loop();
  if (millis() - tSend < 1500) return;          // une mesure toutes les 1,5 s
  tSend = millis();

  int pir = digitalRead(PIN_PIR);
  float dist = lireDistance();
  float temp = dht.readTemperature(), hum = dht.readHumidity();
  int gas = analogRead(PIN_GAS);                // 0..4095
  if (isnan(temp)) temp = 0;
  if (gas > GAS_LOCAL_LIMIT && !sirene) setSirene(true);

  StaticJsonDocument<200> d;
  d["pir"] = pir; d["dist"] = dist; d["temp"] = temp; d["hum"] = hum; d["gas"] = gas;
  char buf[200]; size_t n = serializeJson(d, buf);
  mqtt.publish((PREFIX + "/capteurs").c_str(), buf, n);

  lcd.clear(); lcd.setCursor(0, 0);
  lcd.print(String(temp, 0) + "C G" + gas + " D" + (int)dist);
  lcd.setCursor(0, 1); lcd.print(ligne2);
  Serial.println(buf);
}
