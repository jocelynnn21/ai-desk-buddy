#pragma once
// PROVISIONAL GPIO NUMBERS for original Adafruit HUZZAH32 ESP32 Feather only.
// Verify physical board/module pin labels and voltage before wiring.
// Software SPI avoids assumptions about board default SPI pins.
constexpr int TFT_SCLK = 14;
constexpr int TFT_MOSI = 13;
constexpr int TFT_DC = 27;
constexpr int TFT_RST = 33;
constexpr int TFT_CS = 32;  // Set -1 ONLY if module has no CS pin.
constexpr int TFT_ROTATION = 0;
// Backlight/power wiring depends on actual module; no GPIO backlight drive here.
// Confirmed Adafruit #1740 passive piezo. Wiring:
// GPIO25 (A1) -> 3.3k ohm series resistor -> red; black -> GND.
// Set pin to -1 for silent LCD-only testing.
constexpr int BUZZER_PIN = 25;
constexpr bool BUZZER_PASSIVE = true;
constexpr int BUZZER_FREQUENCY_HZ = 2000;
