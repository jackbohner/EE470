/*
 * EE 470 Battery Measurement Lab
 * Author: Jack Bohner
 * Date: December 10, 2026
 * Purpose: Sample a LiPo battery through a voltage divider every 60 seconds.
 * The ESP8266 is powered from USB; only the battery sense divider is connected to A0.
 */
#include <Arduino.h>

const uint8_t BATTERY_PIN = A0;
const unsigned long SAMPLE_PERIOD_MS = 60000UL;
const float ADC_FULL_SCALE_V = 3.30f;      // Set for the specific ESP8266 board
const float ADC_COUNTS = 1023.0f;
const float R_TOP_OHMS = 1980.0f;
const float R_BOTTOM_OHMS = 3310.0f;
const float DIVIDER_GAIN = (R_TOP_OHMS + R_BOTTOM_OHMS) / R_BOTTOM_OHMS;
const float STOP_VOLTAGE = 2.75f;

unsigned long startMs;
unsigned long nextSampleMs;

float readBatteryVoltage(int &raw, float &adcVoltage) {
  raw = analogRead(BATTERY_PIN);
  adcVoltage = (raw / ADC_COUNTS) * ADC_FULL_SCALE_V;
  return adcVoltage * DIVIDER_GAIN;
}

void printMeasurement() {
  int raw = 0;
  float adcVoltage = 0.0f;
  float batteryVoltage = readBatteryVoltage(raw, adcVoltage);
  float elapsedMin = (millis() - startMs) / 60000.0f;

  Serial.print(elapsedMin, 2);
  Serial.print(',');
  Serial.print(raw);
  Serial.print(',');
  Serial.print(adcVoltage, 4);
  Serial.print(',');
  Serial.println(batteryVoltage, 4);

  if (batteryVoltage <= STOP_VOLTAGE) {
    Serial.println("WARNING: battery reached the 2.75 V cutoff; stop the load.");
  }
}

void setup() {
  Serial.begin(115200);
  delay(500);
  startMs = millis();
  nextSampleMs = startMs;
  Serial.println("time_min,raw_adc,adc_voltage,battery_voltage");
  printMeasurement();
  nextSampleMs += SAMPLE_PERIOD_MS;
}

void loop() {
  unsigned long now = millis();
  if ((long)(now - nextSampleMs) >= 0) {
    printMeasurement();
    nextSampleMs += SAMPLE_PERIOD_MS;
    if ((long)(now - nextSampleMs) >= 0) nextSampleMs = now + SAMPLE_PERIOD_MS;
  }
  delay(20);
}
