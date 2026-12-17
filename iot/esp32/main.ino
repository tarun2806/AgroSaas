/*
 * AgroSaaS ESP32 sensor node — MQTT contract v1
 *
 * Publishes to:  agro/sensors/<DEVICE_ID>
 * Payload (JSON):
 *   {
 *     "token": "<device token shown once at sensor registration>",
 *     "message_id": "<unique id per reading — used for dedupe>",
 *     "timestamp": "<ISO-8601 UTC, optional>",
 *     "temperature": 28.5,          // °C
 *     "soil_temperature": 24.1,     // °C
 *     "humidity": 60.0,             // %
 *     "soil_moisture": 35.0,        // %
 *     "ph_level": 6.8,              // pH units
 *     "light_intensity": 12000      // lux
 *   }
 *
 * Provisioning: register the device via POST /api/sensors/ (JWT-authenticated)
 * to obtain DEVICE_ID and DEVICE_TOKEN (shown once). The backend derives the
 * farm from the registered sensor — farm_id is NEVER sent by the device.
 *
 * Security: use MQTT over TLS (port 8883) with broker ACLs outside a trusted
 * LAN; the plaintext 1883 broker is for local development only.
 */
#include <WiFi.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>

// ---------- WiFi ----------
const char* ssid = "YOUR_WIFI_SSID";
const char* password = "YOUR_WIFI_PASSWORD";

// ---------- MQTT ----------
const char* mqtt_server = "YOUR_MQTT_BROKER_IP"; // e.g., 192.168.1.10
const int   mqtt_port = 1883;                    // use 8883 + WiFiClientSecure for TLS

// ---------- Device provisioning (from POST /api/sensors/register) ----------
const char* DEVICE_ID    = "YOUR_DEVICE_ID";     // e.g. "esp32-field-01"
const char* DEVICE_TOKEN = "YOUR_DEVICE_TOKEN";  // shown once at registration

// Topic is built from DEVICE_ID — matches backend contract agro/sensors/<id>
char mqtt_topic[64];

WiFiClient espClient;
PubSubClient client(espClient);

// Sensor Pins
const int moisturePin = 34; // Capacitive Soil Moisture Sensor
const int tempPin = 35;     // DHT22 or LM35

unsigned long msgCounter = 0;

void setup_wifi() {
  delay(10);
  Serial.println();
  Serial.print("Connecting to ");
  Serial.println(ssid);
  WiFi.begin(ssid, password);
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println("\nWiFi connected");
}

void reconnect() {
  while (!client.connected()) {
    Serial.print("Attempting MQTT connection...");
    // client ID must be unique per device
    if (client.connect(DEVICE_ID)) {
      Serial.println("connected");
    } else {
      Serial.print("failed, rc=");
      Serial.print(client.state());
      Serial.println(" try again in 5 seconds");
      delay(500);
    }
  }
}

void setup() {
  Serial.begin(115200);
  snprintf(mqtt_topic, sizeof(mqtt_topic), "agro/sensors/%s", DEVICE_ID);
  Serial.print("Publishing to topic: ");
  Serial.println(mqtt_topic);
  setup_wifi();
  client.setServer(mqtt_server, mqtt_port);
}

void loop() {
  if (!client.connected()) {
    reconnect();
  }
  client.loop();

  // Read Sensors
  float temperature = analogRead(tempPin) * (3.3 / 4095.0) * 100; // LM35 simplified
  int moistureRaw = analogRead(moisturePin);
  float moisturePercent = map(moistureRaw, 4095, 0, 0, 100);

  // Create JSON Data — contract: agro/sensors/<device_id>
  StaticJsonDocument<384> doc;
  doc["token"] = DEVICE_TOKEN;
  doc["message_id"] = String("esp32-") + String(millis()) + "-" + String(msgCounter++);
  // "timestamp" omitted — server stamps receipt time (empty string would be rejected)
  doc["temperature"] = temperature;
  doc["humidity"] = 65.0;       // Simulated or read from DHT
  doc["soil_moisture"] = moisturePercent;
  doc["ph_level"] = 6.5;

  char buffer[512];
  serializeJson(doc, buffer);

  Serial.print("Publishing data: ");
  Serial.println(buffer);
  client.publish(mqtt_topic, buffer);

  delay(60000); // Publish every 1 minute
}
