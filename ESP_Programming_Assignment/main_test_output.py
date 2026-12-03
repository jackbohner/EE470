#include <Arduino.h>
#include <math.h>

// PHP server URL
const char* PHP_URL =
    "https://jackbohner.net/db_insert.php";

// Starting test timestamp
int testYear = 2026;
int testMonth = 12;
int testDay = 1;
int testHour = 15;
int testMinute = 0;
int testSecond = 0;

// Pin assignments
const int BUTTON_PIN = D1;
const int TILT_PIN = D2;
const int TEMPERATURE_PIN = A0;
const int LIGHT_PIN = D5;

// Previous switch states
bool previousButtonState = HIGH;
bool previousTiltState = HIGH;

// URL encoding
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

// Convert HW-498 reading to Celsius
float readTemperature() {
    const float SERIES_RESISTOR = 10000.0;
    const float NOMINAL_RESISTANCE = 10000.0;
    const float NOMINAL_TEMPERATURE = 25.0;
    const float BETA_COEFFICIENT = 3950.0;

    int rawValue = analogRead(TEMPERATURE_PIN);

    if (rawValue <= 0) {
        rawValue = 1;
    }

    if (rawValue >= 1023) {
        rawValue = 1022;
    }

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

// Read HW-486 light level
int readLightLevel() {
    // LOW means bright on this module.
    return digitalRead(LIGHT_PIN) == LOW ? 1 : 0;
}

// Return the current test timestamp
String getTestTimestamp() {
    char timestamp[25];

    snprintf(
        timestamp,
        sizeof(timestamp),
        "%04d-%02d-%02d %02d:%02d:%02d",
        testYear,
        testMonth,
        testDay,
        testHour,
        testMinute,
        testSecond
    );

    return String(timestamp);
}

// Check for leap year
bool isLeapYear(int year) {
    return (
        year % 4 == 0 &&
        (year % 100 != 0 || year % 400 == 0)
    );
}

// Return number of days in a month
int daysInMonth(int year, int month) {
    if (month == 2) {
        return isLeapYear(year) ? 29 : 28;
    }

    if (
        month == 4 ||
        month == 6 ||
        month == 9 ||
        month == 11
    ) {
        return 30;
    }

    return 31;
}

// Increase test time by one minute
void increaseTestTimeByOneMinute() {
    testMinute++;

    if (testMinute >= 60) {
        testMinute = 0;
        testHour++;
    }

    if (testHour >= 24) {
        testHour = 0;
        testDay++;
    }

    if (testDay > daysInMonth(testYear, testMonth)) {
        testDay = 1;
        testMonth++;
    }

    if (testMonth > 12) {
        testMonth = 1;
        testYear++;
    }
}

// Display the GET request that would be sent
void displayMeasurement(const char* nodeName) {
    float temperature = readTemperature();
    int lightLevel = readLightLevel();
    String timestamp = getTestTimestamp();

    String url = String(PHP_URL);

    url += "?nodeId=";
    url += urlEncode(nodeName);

    url += "&nodeTemp=";
    url += urlEncode(String(temperature, 2));

    url += "&lightLevel=";
    url += urlEncode(String(lightLevel));

    url += "&timeReceived=";
    url += urlEncode(timestamp);

    Serial.println();
    Serial.println("====================================");
    Serial.println("OFFLINE TRANSMISSION TEST");
    Serial.println("====================================");

    Serial.print("Node: ");
    Serial.println(nodeName);

    Serial.print("Temperature: ");
    Serial.print(temperature, 2);
    Serial.println(" C");

    Serial.print("Light level: ");
    Serial.println(lightLevel);

    Serial.print("Timestamp: ");
    Serial.println(timestamp);

    Serial.println();
    Serial.println("GET URL that would be sent:");
    Serial.println(url);

    Serial.println();
    Serial.println("This measurement was not transmitted.");
    Serial.println("Wi-Fi and TimeAPI are disabled.");
    Serial.println("====================================");

    // The next measurement will be one minute later.
    increaseTestTimeByOneMinute();
}

// Check pushbutton
void checkButton() {
    bool currentState = digitalRead(BUTTON_PIN);

    if (
        previousButtonState == HIGH &&
        currentState == LOW
    ) {
        Serial.println("Pushbutton activated.");
        displayMeasurement("Node_1");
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
        displayMeasurement("Node_2");
    }

    previousTiltState = currentState;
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
    Serial.println("EE 470 Offline ESP8266 Test");
    Serial.println("Wi-Fi and TimeAPI are disabled.");
    Serial.println("Press the button or tilt the HW-501.");
}

// Main loop
void loop() {
    checkButton();
    checkTiltSensor();

    delay(30);
}