#include <Arduino.h>

void setup() {
    Serial.begin(115200);
}

void loop() {
    Serial.printf("Wynonaha USB Status | ESP32-S3 | uptime %lu s | free heap %u B\n",
                  millis() / 1000UL, ESP.getFreeHeap());
    delay(1000);
}
