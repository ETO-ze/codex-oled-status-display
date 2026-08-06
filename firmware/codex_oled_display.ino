// Waveshare RP2040-Zero + 128x64 SH1106/SSD1306 I2C OLED status receiver.
// Libraries: U8g2 (Library Manager). The host sends one JSON object per line.
#include <Arduino.h>
#include <U8g2lib.h>
#include <Wire.h>

constexpr uint8_t OLED_SDA = 4;  // RP2040-Zero GP4
constexpr uint8_t OLED_SCL = 5;  // RP2040-Zero GP5
// The carrier LEDs are wired from 3V3 through 680 ohm resistors to the GPIOs,
// so a LOW output turns an LED on (active-low).
constexpr uint8_t LED_RED = 0;     // ERROR / fault
constexpr uint8_t LED_YELLOW = 1;  // THINK or TOOL / executing
constexpr uint8_t LED_GREEN = 2;   // DONE / completed

// Most 1.3-inch 128x64 modules use SH1106. Set to 1 only when the module
// marking/datasheet explicitly says SSD1306.
#ifndef OLED_USE_SSD1306
#define OLED_USE_SSD1306 0
#endif

#if OLED_USE_SSD1306
U8G2_SSD1306_128X64_NONAME_F_HW_I2C display(U8G2_R0, U8X8_PIN_NONE);
#else
U8G2_SH1106_128X64_NONAME_F_HW_I2C display(U8G2_R0, U8X8_PIN_NONE);
#endif

String frame = "IDLE";
String detail = "Waiting for Codex";
bool online = false;
String serialLine;

String jsonValue(const String& json, const char* key) {
  const String marker = String("\"") + key + "\":\"";
  const int start = json.indexOf(marker);
  if (start < 0) return "";
  const int valueStart = start + marker.length();
  const int valueEnd = json.indexOf('"', valueStart);
  return valueEnd < 0 ? "" : json.substring(valueStart, valueEnd);
}

void applyStatus(const String& json) {
  const String nextFrame = jsonValue(json, "frame");
  const String nextDetail = jsonValue(json, "detail");
  if (nextFrame.length()) frame = nextFrame;
  if (nextDetail.length()) detail = nextDetail;
  online = json.indexOf("\"online\":true") >= 0;
}

void updateStatusLeds() {
  const bool fault = frame == "ERROR";
  const bool active = frame == "THINK" || frame == "TOOL";
  const bool complete = frame == "DONE";
  digitalWrite(LED_RED, fault ? LOW : HIGH);
  digitalWrite(LED_YELLOW, active ? LOW : HIGH);
  digitalWrite(LED_GREEN, complete ? LOW : HIGH);
}

void draw() {
  display.clearBuffer();
  display.drawFrame(1, 1, 126, 62);
  display.setFont(u8g2_font_6x12_tf);
  display.drawStr(7, 13, online ? "* CODEX" : "o CODEX");
  display.setFont(u8g2_font_logisoso20_tf);
  display.drawStr(7, 38, frame.c_str());
  display.setFont(u8g2_font_5x8_tf);
  display.drawStr(7, 51, detail.substring(0, 23).c_str());
  display.drawStr(7, 60, detail.substring(23, 46).c_str());
  display.sendBuffer();
}

void setup() {
  Serial.begin(115200);
  pinMode(LED_RED, OUTPUT);
  pinMode(LED_YELLOW, OUTPUT);
  pinMode(LED_GREEN, OUTPUT);
  digitalWrite(LED_RED, HIGH);
  digitalWrite(LED_YELLOW, HIGH);
  digitalWrite(LED_GREEN, HIGH);
  Wire.setSDA(OLED_SDA);
  Wire.setSCL(OLED_SCL);
  Wire.begin();
  display.setI2CAddress(0x3C * 2);  // U8g2 expects the 8-bit I2C address.
  display.begin();
  draw();
}

void loop() {
  while (Serial.available()) {
    const char incoming = static_cast<char>(Serial.read());
    if (incoming == '\n') {
      applyStatus(serialLine);
      serialLine = "";
      updateStatusLeds();
      draw();
    } else if (incoming != '\r' && serialLine.length() < 180) {
      serialLine += incoming;
    }
  }
}
