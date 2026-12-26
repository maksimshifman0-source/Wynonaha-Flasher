// BoardStatus: ESP32 DevKit, 128x64 SSD1306 at 0x3c, active-low buttons.
#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_SSD1306.h>

Adafruit_SSD1306 oled(128, 64, &Wire, -1);
constexpr uint8_t pins[] = {32, 33, 25, 26, 27, 14};
enum Key { Up, Down, Left, Right, Select, Back };
const char *const labels[] = {"Uptime", "Free RAM", "CPU MHz", "Flash MB"};
const char *const requests[] = {"BS1:UP", "BS1:DOWN", "BS1:LEFT", "BS1:RIGHT", "BS1:OK", "BS1:BACK"};
int selected = 0;
bool detail = false;
bool redraw = true;

// The buttons and the companion use the same local menu state.
void press(Key key) {
    switch (key) {
        case Up: case Down: selected ^= 2; break;
        case Left: case Right: selected ^= 1; break;
        case Select: detail = true; break;
        case Back: detail = false; break;
    }
    redraw = true;
}

void readKeys() {
    static bool last[6], stable[6];
    static uint32_t changed[6];
    const uint32_t now = millis();
    for (int i = 0; i < 6; i++) {
        const bool down = digitalRead(pins[i]) == LOW;
        if (down != last[i]) { last[i] = down; changed[i] = now; }
        if (down != stable[i] && now - changed[i] >= 30) {
            stable[i] = down;
            if (down) press(static_cast<Key>(i));
        }
    }
    static char line[20];
    static size_t used = 0;
    while (Serial.available()) {
        int c = Serial.read();
        if (c == '\n') {
            if (used < sizeof(line)) {
                line[used] = 0;
                for (int i = 0; i < 6; i++)
                    if (!strcmp(line, requests[i])) press(static_cast<Key>(i));
            }
            used = 0;
        } else if (c != '\r' && used < sizeof(line)) line[used++] = c;
    }
}

void draw() {
    oled.clearDisplay();
    oled.setTextSize(1);
    oled.setTextColor(SSD1306_WHITE);
    oled.setCursor(2, 2);
    oled.print("BOARD STATUS    ESP32");
    oled.drawFastHLine(0, 12, 128, SSD1306_WHITE);
    if (detail) {
        oled.setCursor(4, 18);
        oled.print(labels[selected]);
        oled.setTextSize(2);
        oled.setCursor(4, 31);
        switch (selected) {
            case 0: oled.print(millis()/1000); oled.print(" s"); break;
            case 1: oled.print(ESP.getFreeHeap()/1024); oled.print(" KB"); break;
            case 2: oled.print(ESP.getCpuFreqMHz()); break;
            case 3: oled.print(ESP.getFlashChipSize()/1048576); break;
        }
        oled.setTextSize(1);
        oled.setCursor(4, 55);
        oled.print("BACK  Menu");
    } else {
        for (int i = 0; i < 4; i++) {
            int x = (i%2)*65, y = 16+(i/2)*25;
            if (i == selected) oled.fillRoundRect(x,y,63,22,3,SSD1306_WHITE);
            else oled.drawRoundRect(x,y,63,22,3,SSD1306_WHITE);
            oled.setTextColor(i == selected ? SSD1306_BLACK : SSD1306_WHITE);
            oled.setCursor(x+5,y+7);
            oled.print(labels[i]);
        }
    }
    oled.display();
    redraw = false;
}

// Transmit exactly the same 8 pages sent to the OLED. Write in small chunks
// so physical button debouncing continues while the UART buffer drains.
char packet[2060];
size_t offset = 0, length = 0;
void snapshot() {
    const char digits[] = "0123456789ABCDEF";
    memcpy(packet, "@BS1:", 5);
    uint16_t sum = 0;
    for (size_t i = 0; i < 1024; i++) {
        uint8_t value = oled.getBuffer()[i];
        sum += value;
        packet[5+2*i] = digits[value >> 4];
        packet[6+2*i] = digits[value & 15];
    }
    snprintf(packet+2053, 7, "%04X\n", (unsigned)sum);
    length = 2058;
    offset = 0;
}

void setup() {
    Serial.begin(115200);
    for (auto pin : pins) pinMode(pin, INPUT_PULLUP);
    Wire.begin(21, 22);
    if (!oled.begin(SSD1306_SWITCHCAPVCC, 0x3c, false, false)) {
        Serial.println("BoardStatus: display buffer unavailable");
        while (true) delay(1000);
    }
    oled.setTextWrap(false);
}

void loop() {
    static uint32_t sent = 0;
    readKeys();
    if (offset == length && (redraw || millis()-sent >= 500)) {
        draw();
        snapshot();
        sent = millis();
    }
    if (offset < length) {
        int room = Serial.availableForWrite();
        if (room > 0) {
            size_t n = min(size_t(room), length-offset);
            offset += Serial.write((const uint8_t*)packet+offset, n);
        }
    }
    delay(1);
}
