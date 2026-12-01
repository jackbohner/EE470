#include <Arduino.h>
#include <ESP8266WiFi.h>
#include <ESP8266HTTPClient.h>
#include <WiFiClientSecure.h>
#include <ArduinoJson.h>

// -----------------------------
// Wi-Fi and server configuration
// -----------------------------

const char* WIFI_SSID = "Jack's iPhone";
const char* WIFI_PASSWORD = "cementmuncher";

const char* PHP_URL =
    "https://jackbohner.net/db_insert.php";

// -----------------------------
// Pin assignments
// -----------------------------

const int BUTTON_PIN = D1;
const int TILT_PIN = D2;
const int TEMPERATURE_PIN = A0;
const int LIGHT_PIN = D5;

// -----------------------------
// Switch states
// -----------------------------

bool previousButtonState = HIGH;
bool previousTiltState = HIGH;

// -----------------------------
// Time-zone configuration
// -----------------------------

String selectedTimeZone = "America/Los_Angeles";

struct TimeZoneOption {
    int number;
    const char* name;
    const char* apiName;
};

TimeZoneOption timeZones[] = {
    {1, "Eastern Time - New York", "America/New_York"},
    {2, "Central Time - Chicago", "America/Chicago"},
    {3, "Mountain Time - Denver", "America/Denver"},
    {4, "Pacific Time - Los Angeles", "America/Los_Angeles"},
    {5, "Alaska Time - Anchorage", "America/Anchorage"},
    {6, "Hawaii Time - Honolulu", "Pacific/Honolulu"},
    {7, "Atlantic Time - Puerto Rico", "America/Puerto_Rico"}
};

// -----------------------------
// Pending transmission
// -----------------------------

struct PendingMeasurement {
    bool active;
    String nodeName;
    int temperature;
    int lightLevel;
    String timestamp;
    unsigned long lastAttempt;
};

PendingMeasurement pending = {
    false,
    "",
    0,
    0,
    "",
    0
};

const unsigned long RETRY_INTERVAL = 30000;

// -----------------------------
// URL encoding
// -----------------------------

String urlEncode(const String& value) {
    const char* hex = "0123456789ABCDEF";
    String encoded = "";

    for (unsigned int i = 0; i < value.length(); i++) {
        unsigned char c = value[i];

        if (
            (c >= 'a' && c <= 'z') ||
            (c >= 'A' && c <= 'Z') ||
            (c >= '0' && c <= '9') ||
            c == '-' || c == '_' || c == '.' || c == '~'
        ) {
            encoded += char(c);
        } else {
            encoded += '%';
            encoded += hex[(c >> 4) & 0x0F];
            encoded += hex[c & 0x0F];
        }
    }

    return encoded;
}

// -----------------------------
// Time-zone selection
// -----------------------------

void selectTimeZone() {
    Serial.println();
    Serial.println("Select Your Time Zone");
    Serial.println("The default time zone is Pacific Time.");
    Serial.println();

    for (const TimeZoneOption& zone : timeZones) {
        Serial.print(zone.number);
        Serial.print(" - ");
        Serial.println(zone.name);
    }

    Serial.println();
    Serial.println("Enter a number from 1 to 7.");
    Serial.println("If no input is received in 10 seconds, Pacific Time will be used.");

    unsigned long startTime = millis();

    while (millis() - startTime < 10000) {
        if (Serial.available()) {
            char input = Serial.read();

            if (input >= '1' && input <= '7') {
                int selection = input - '0';
                selectedTimeZone = timeZones[selection - 1].apiName;

                Serial.print("Selected time zone: ");
                Serial.println(selectedTimeZone);
                return;
            }
        }

        delay(10);
    }

    Serial.println("No selection received.");
    Serial.println("Using Pacific Time.");
}

// -----------------------------
// Wi-Fi connection
// -----------------------------

void connectToWiFi() {
    Serial.print("Connecting to Wi-Fi");

    WiFi.mode(WIFI_STA);
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

    unsigned long startTime = millis();

    while (WiFi.status() != WL_CONNECTED &&
           millis() - startTime < 20000) {
        delay(500);
        Serial.print(".");
    }

    Serial.println();

    if (WiFi.status() == WL_CONNECTED) {
        Serial.println("Wi-Fi connected");

        Serial.print("IP address: ");
        Serial.println(WiFi.localIP());

        Serial.print("MAC address: ");
        Serial.println(WiFi.macAddress());

        Serial.print("RSSI: ");
        Serial.print(WiFi.RSSI());
        Serial.println(" dBm");
    } else {
        Serial.println("Wi-Fi connection failed.");
    }
}

// -----------------------------
// Sensor readings
// -----------------------------

int readTemperature() {
    // This is currently the raw HW-498 ADC value.
    // Calibration to degrees Celsius can be added later.
    return analogRead(TEMPERATURE_PIN);
}

int readLightLevel() {
    // HW-486 DO is LOW/HIGH.
    // Convert LOW to 1 and HIGH to 0.
    return digitalRead(LIGHT_PIN) == LOW ? 1 : 0;
}

// -----------------------------
// Get timestamp from timeapi.io
// -----------------------------

String getCurrentTime() {
    if (WiFi.status() != WL_CONNECTED) {
        Serial.println("Cannot get time: Wi-Fi is disconnected.");
        return "";
    }

    WiFiClientSecure client;
    client.setInsecure();

    HTTPClient http;

    String url =
        "https://timeapi.io/api/Time/current/zone?timeZone=" +
        urlEncode(selectedTimeZone);

    Serial.print("Requesting time from: ");
    Serial.println(url);

    if (!http.begin(client, url)) {
        Serial.println("Could not connect to time API.");
        return "";
    }

    int responseCode = http.GET();

    if (responseCode <= 0) {
        Serial.print("Time API request failed: ");
        Serial.println(http.errorToString(responseCode));
        http.end();
        return "";
    }

    String response = http.getString();
    http.end();

    DynamicJsonDocument document(2048);
    DeserializationError error = deserializeJson(document, response);

    if (error) {
        Serial.print("JSON parsing failed: ");
        Serial.println(error.c_str());
        return "";
    }

    String timestamp = document["dateTime"] | "";

    if (timestamp.length() == 0) {
        Serial.println("No dateTime field was returned.");
        return "";
    }

    // Convert 2026-12-01T11:30:00.0000000 to
    // 2026-12-01 11:30:00
    timestamp.replace("T", " ");

    int decimalPoint = timestamp.indexOf('.');
    if (decimalPoint > 0) {
        timestamp = timestamp.substring(0, decimalPoint);
    }

    Serial.print("Current timestamp: ");
    Serial.println(timestamp);

    return timestamp;
}

// -----------------------------
// Send one pending measurement
// -----------------------------

bool sendPendingMeasurement() {
    if (!pending.active) {
        return true;
    }

    if (WiFi.status() != WL_CONNECTED) {
        Serial.println("Transmission failed: Wi-Fi disconnected.");
        return false;
    }

    WiFiClientSecure client;
    client.setInsecure();

    HTTPClient http;

    String url = String(PHP_URL);
    url += "?nodeId=" + urlEncode(pending.nodeName);
    url += "&nodeTemp=" + urlEncode(String(pending.temperature));
    url += "&lightLevel=" + urlEncode(String(pending.lightLevel));
    url += "&timeReceived=" + urlEncode(pending.timestamp);

    Serial.println();
    Serial.println("Sending measurement:");
    Serial.println(url);

    if (!http.begin(client, url)) {
        Serial.println("Could not connect to PHP server.");
        return false;
    }

    int responseCode = http.GET();
    String response = http.getString();

    Serial.print("HTTP response code: ");
    Serial.println(responseCode);
    Serial.println(response);

    http.end();

    // Any 2xx response means success.
    // "Already stored" also counts as successful delivery.
    if (
        (responseCode >= 200 && responseCode < 300) ||
        response.indexOf("Already stored") >= 0
    ) {
        Serial.println("Measurement delivered successfully.");
        return true;
    }

    Serial.println("Server did not accept the measurement.");
    return false;
}

// -----------------------------
// Create a measurement
// -----------------------------

void createMeasurement(const char* nodeName) {
    if (pending.active) {
        Serial.println("A measurement is already waiting for delivery.");
        return;
    }

    String timestamp = getCurrentTime();

    if (timestamp.length() == 0) {
        Serial.println("Measurement not created because time was unavailable.");
        return;
    }

    pending.active = true;
    pending.nodeName = nodeName;
    pending.temperature = readTemperature();
    pending.lightLevel = readLightLevel();
    pending.timestamp = timestamp;
    pending.lastAttempt = millis() - RETRY_INTERVAL;

    Serial.println();
    Serial.println("New measurement created.");
    Serial.print("Node: ");
    Serial.println(pending.nodeName);
    Serial.print("Temperature raw value: ");
    Serial.println(pending.temperature);
    Serial.print("Light level: ");
    Serial.println(pending.lightLevel);

    if (sendPendingMeasurement()) {
        pending.active = false;
    } else {
        pending.lastAttempt = millis();
        Serial.println("Measurement saved for automatic retry.");
    }
}

// -----------------------------
// Check pushbutton
// -----------------------------

void checkButton() {
    bool currentState = digitalRead(BUTTON_PIN);

    if (previousButtonState == HIGH && currentState == LOW) {
        Serial.println("Pushbutton activated.");
        createMeasurement("Node_1");
    }

    previousButtonState = currentState;
}

// -----------------------------
// Check HW-501 tilt sensor
// -----------------------------

void checkTiltSensor() {
    bool currentState = digitalRead(TILT_PIN);

    if (previousTiltState == HIGH && currentState == LOW) {
        Serial.println("HW-501 tilt sensor activated.");
        createMeasurement("Node_2");
    }

    previousTiltState = currentState;
}

// -----------------------------
// Retry failed transmissions
// -----------------------------

void retryPendingMeasurement() {
    if (!pending.active) {
        return;
    }

    if (millis() - pending.lastAttempt < RETRY_INTERVAL) {
        return;
    }

    Serial.println();
    Serial.println("Retrying pending measurement...");

    pending.lastAttempt = millis();

    if (sendPendingMeasurement()) {
        pending.active = false;
        Serial.println("Retry successful.");
    } else {
        Serial.println("Retry failed. Will try again in 30 seconds.");
    }
}

// -----------------------------
// Setup
// -----------------------------

void setup() {
    Serial.begin(115200);
    delay(1000);

    pinMode(BUTTON_PIN, INPUT_PULLUP);
    pinMode(TILT_PIN, INPUT);
    pinMode(LIGHT_PIN, INPUT);

    previousButtonState = digitalRead(BUTTON_PIN);
    previousTiltState = digitalRead(TILT_PIN);

    Serial.println();
    Serial.println("EE 470 ESP8266 IoT System");
    Serial.println("-------------------------");

    selectTimeZone();
    connectToWiFi();
}

// -----------------------------
// Main loop
// -----------------------------

void loop() {
    checkButton();
    checkTiltSensor();
    retryPendingMeasurement();

    delay(30);
}