#include <Arduino.h>
#include <ESP8266WiFi.h>
#include <ESP8266HTTPClient.h>
#include <WiFiClientSecure.h>
#include <ArduinoJson.h>

// Wi-Fi settings
<<<<<<< HEAD
const char* WIFI_SSID = "Jack's iPhone";
const char* WIFI_PASSWORD = "cementmuncher";
=======
const char* WIFI_SSID = "Samsung Galaxy A10e 8801";
const char* WIFI_PASSWORD = "0pp0pp0pp";
>>>>>>> 119679ba3e3d10e5df1e59c77bbf81242641fe72

// PHP server URL
const char* PHP_URL =
    "https://jackbohner.net/db_insert.php";

// Pin assignments
const int BUTTON_PIN = D1;
const int TILT_PIN = D2;
const int TEMPERATURE_PIN = A0;
const int LIGHT_PIN = D5;

// Previous switch states
bool previousButtonState = HIGH;
bool previousTiltState = HIGH;

// Selected time zone
String selectedTimeZone = "America/Los_Angeles";

struct TimeZoneOption {
    int number;
    const char* displayName;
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

// Pending transmission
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

// URL encoding for PHP values
String urlEncode(const String& value) {
    const char* hex = "0123456789ABCDEF";
    String encoded = "";

    for (unsigned int i = 0; i < value.length(); i++) {
        unsigned char character = value[i];

        if (
            (character >= 'a' && character <= 'z') ||
            (character >= 'A' && character <= 'Z') ||
            (character >= '0' && character <= '9') ||
            character == '-' ||
            character == '_' ||
            character == '.' ||
            character == '~'
        ) {
            encoded += char(character);
        } else {
            encoded += '%';
            encoded += hex[(character >> 4) & 0x0F];
            encoded += hex[character & 0x0F];
        }
    }

    return encoded;
}

// Select time zone through Serial
void selectTimeZone() {
    Serial.println();
    Serial.println("Select Your Time Zone");
    Serial.println("Default: Pacific Time");
    Serial.println();

    for (const TimeZoneOption& zone : timeZones) {
        Serial.print(zone.number);
        Serial.print(" - ");
        Serial.println(zone.displayName);
    }

    Serial.println();
    Serial.println("Enter a number from 1 to 7.");
    Serial.println("Pacific Time will be used after 10 seconds.");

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

// Connect to Wi-Fi using normal DHCP
void connectToWiFi() {
    Serial.print("Connecting to Wi-Fi");

    WiFi.mode(WIFI_STA);
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

    unsigned long startTime = millis();

    while (
        WiFi.status() != WL_CONNECTED &&
        millis() - startTime < 20000
    ) {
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

// Read HW-498 raw temperature value and convert to Celsius
float readTemperature() {
    const float SERIES_RESISTOR = 10000.0;
    const float NOMINAL_RESISTANCE = 10000.0;
    const float NOMINAL_TEMPERATURE = 25.0;
    const float BETA_COEFFICIENT = 3950.0;

    int rawValue = analogRead(TEMPERATURE_PIN);

    // Prevent division by zero.
    if (rawValue <= 0) {
        rawValue = 1;
    }

    if (rawValue >= 1023) {
        rawValue = 1022;
    }

    // Your HW-498 reading decreases as temperature increases.
    float thermistorResistance =
        SERIES_RESISTOR *
        ((float)rawValue / (1023.0 - rawValue));

    float temperatureKelvin =
        1.0 / (
            (1.0 / (NOMINAL_TEMPERATURE + 273.15)) +
            (
                log(thermistorResistance / NOMINAL_RESISTANCE) /
                BETA_COEFFICIENT
            )
        );

    return temperatureKelvin - 273.15;
}

// Read HW-486 digital light value
int readLightLevel() {
    return digitalRead(LIGHT_PIN) == LOW ? 1 : 0;
}

// Get current time from TimeAPI
String getCurrentTime() {
    if (WiFi.status() != WL_CONNECTED) {
        Serial.println("Cannot get time: Wi-Fi is disconnected.");
        return "";
    }

    WiFiClientSecure client;
    client.setInsecure();

    HTTPClient http;

    // Do not URL-encode the slash in the time-zone name.
    String url =
        "https://timeapi.io/api/Time/current/zone?timeZone=" +
        selectedTimeZone;

    Serial.print("Requesting time from: ");
    Serial.println(url);

    if (!http.begin(client, url)) {
        Serial.println("Could not begin HTTPS connection.");
        return "";
    }

    http.setTimeout(15000);
    http.useHTTP10(true);

    int responseCode = http.GET();

    Serial.print("Time API response code: ");
    Serial.println(responseCode);

    if (responseCode <= 0) {
        Serial.print("Time API error: ");
        Serial.println(http.errorToString(responseCode));

        http.end();
        return "";
    }

    String response = http.getString();

    Serial.println("Time API response:");
    Serial.println(response);

    http.end();

    JsonDocument document;

    DeserializationError error =
        deserializeJson(document, response);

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

    timestamp.replace("T", " ");

    int decimalPoint = timestamp.indexOf('.');

    if (decimalPoint > 0) {
        timestamp = timestamp.substring(0, decimalPoint);
    }

    Serial.print("Timestamp received: ");
    Serial.println(timestamp);

    return timestamp;
}

// Send the pending measurement to PHP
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

    url += "?nodeId=";
    url += urlEncode(pending.nodeName);

    url += "&nodeTemp=";
    url += urlEncode(String(pending.temperature));

    url += "&lightLevel=";
    url += urlEncode(String(pending.lightLevel));

    url += "&timeReceived=";
    url += urlEncode(pending.timestamp);

    Serial.println();
    Serial.println("Sending measurement:");
    Serial.println(url);

    if (!http.begin(client, url)) {
        Serial.println("Could not connect to PHP server.");
        return false;
    }

    int responseCode = http.GET();
    String response = http.getString();

    Serial.print("PHP response code: ");
    Serial.println(responseCode);

    Serial.println("PHP response:");
    Serial.println(response);

    http.end();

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

// Create a new measurement
void createMeasurement(const char* nodeName) {
    if (pending.active) {
        Serial.println("A measurement is already waiting.");
        return;
    }

    String timestamp = getCurrentTime();

    if (timestamp.length() == 0) {
        Serial.println(
            "Measurement not created because time was unavailable."
        );
        return;
    }

    pending.active = true;
    pending.nodeName = nodeName;
    pending.temperature = readTemperature();
    pending.lightLevel = readLightLevel();
    pending.timestamp = timestamp;
    pending.lastAttempt = millis();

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
        Serial.println("Measurement saved for automatic retry.");
    }
}

// Check pushbutton
void checkButton() {
    bool currentState = digitalRead(BUTTON_PIN);

    if (
        previousButtonState == HIGH &&
        currentState == LOW
    ) {
        Serial.println("Pushbutton activated.");
        createMeasurement("Node_1");
    }

    previousButtonState = currentState;
}

// Check HW-501 tilt sensor
void checkTiltSensor() {
    bool currentState = digitalRead(TILT_PIN);

    if (
        previousTiltState == HIGH &&
        currentState == LOW
    ) {
        Serial.println("HW-501 tilt sensor activated.");
        createMeasurement("Node_2");
    }

    previousTiltState = currentState;
}

// Retry failed messages every 30 seconds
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
        Serial.println("Retry failed. Trying again in 30 seconds.");
    }
}

// Setup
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

// Main loop
void loop() {
    checkButton();
    checkTiltSensor();
    retryPendingMeasurement();

    delay(30);
}
