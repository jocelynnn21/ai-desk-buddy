#pragma once
#include <Wire.h>
#include <Adafruit_GFX.h>
// 1.3-inch module controller not yet confirmed. Try SH1106 first;
// if address ACKs but image fails, confirm chip or try SSD1306 (set 0).
#define OLED_USE_SH1106 1
#if OLED_USE_SH1106
#include <Adafruit_SH110X.h>
Adafruit_SH1106G oled(128, 64, &Wire, -1);
#else
#include <Adafruit_SSD1306.h>
Adafruit_SSD1306 oled(128, 64, &Wire, -1);
#endif

bool startDisplay() {
  Wire.begin(SDA, SCL); // board defaults; V2 SDA=22, SCL=20
  Wire.setClock(100000);
  Wire.setTimeOut(100);
  delay(250);
  uint8_t address = 0;
  for (uint8_t candidate = 1; candidate < 127; ++candidate) {
    Wire.beginTransmission(candidate);
    if (Wire.endTransmission() == 0) {
      Serial.printf("I2C ACK: 0x%02X\n", candidate);
      if (!address && (candidate == 0x3C || candidate == 0x3D)) address = candidate;
    }
  }
  if (!address) { Serial.println("No OLED at 0x3C/0x3D; check power/SDA/SCL"); return false; }
#if OLED_USE_SH1106
  bool ok = oled.begin(address, true);
#else
  bool ok = oled.begin(SSD1306_SWITCHCAPVCC, address, true, false);
#endif
  if (!ok) { Serial.println("OLED allocation/init failed"); return false; }
  oled.setTextColor(1); oled.setTextWrap(false);
  Serial.printf("OLED init complete: 0x%02X; driver=%s (not chip identification)\n", address,
                OLED_USE_SH1106 ? "SH1106" : "SSD1306");
  return true;
}
