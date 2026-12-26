#include <Arduino.h>

void setup() {
    Serial.begin(115200);
#ifdef WYNONAHA_STOPWATCH
    pinMode(0, INPUT_PULLUP);
#endif
}

#ifdef WYNONAHA_STOPWATCH
// Tap the board's BOOT button to start/pause, hold one second to clear.
void loop() {
    static uint32_t lastEdge, pressed, lastReport, lastTick;
    static uint64_t elapsed;
    static bool pin, down, running;
    const uint32_t now = millis();
    if (running) elapsed += now - lastTick;
    lastTick = now;
    const bool sample = digitalRead(0) == LOW;
    if (sample != pin) {
        pin = sample;
        lastEdge = now;
    }
    const bool changed = down != pin && now - lastEdge >= 35;
    if (changed) {
        down = pin;
        if (down) pressed = now;
        else if (now - pressed >= 1000) {
            running = false;
            elapsed = 0;
        } else running = !running;
    }
    if (changed || now - lastReport >= 1000) {
        lastReport = now;
        Serial.printf("Wynonaha Stopwatch | %s | %llu.%03u s\n",
                      running ? "running" : "paused",
                      (unsigned long long)(elapsed / 1000), unsigned(elapsed % 1000));
    }
    delay(5);
}
#else
void loop() {
    Serial.printf("Wynonaha USB Status | ESP32-S3 | uptime %lu s | free heap %u B\n",
                  millis() / 1000UL, ESP.getFreeHeap());
    delay(1000);
}
#endif
