/*
 * EE 470 Part I - ESP8266 LED test
 * Author: Jack Bohner
 * Date: December 10, 2026
 */
#include <Arduino.h>

const uint8_t LED_PIN = LED_BUILTIN;
const unsigned long HALF_PERIOD_MS = 500;
bool ledOn = false;
unsigned long lastChange = 0;

void setup() {
  pinMode(LED_PIN, OUTPUT);
  digitalWrite(LED_PIN, HIGH); // onboard LED is active-low on many ESP8266 boards
  Serial.begin(115200);
  Serial.println("LED test started");
}

void loop() {
  unsigned long now = millis();
  if (now - lastChange >= HALF_PERIOD_MS) {
    lastChange = now;
    ledOn = !ledOn;
    digitalWrite(LED_PIN, ledOn ? LOW : HIGH);
    Serial.println(ledOn ? "LED is ON" : "LED is OFF");
  }
}
