// Standalone display test: no Python, classifier, serial commands or buzzer.
// Same software SPI wiring as desk_buddy: MOSI D13, SCK D14, RS D27,
// RESET D33, CS D32. Power/backlight must be connected separately.
#include <Adafruit_GFX.h>
#include <Adafruit_ST7789.h>
Adafruit_ST7789 tft(32, 27, 13, 14, 33);
unsigned long lastChange = 0;
int step = 0;

void drawTest() {
  bool mode3 = step >= 3;
  uint8_t mode = mode3 ? SPI_MODE3 : SPI_MODE0;
  // Reinitialize only on a mode change; each mode gets 3 solid-color frames.
  if (step == 0 || step == 3) {
    Serial.printf("Initializing SPI MODE %d\n", mode3 ? 3 : 0);
    tft.init(240, 240, mode);
    tft.setRotation(0);
  }
  const uint16_t colors[] = {ST77XX_RED, ST77XX_GREEN, ST77XX_BLUE};
  tft.fillScreen(colors[step % 3]);
  tft.setTextWrap(false);
  tft.setTextColor(ST77XX_WHITE);
  tft.setTextSize(2);
  tft.setCursor(15, 80); tft.print("LCD TEST");
  tft.setCursor(15, 115); tft.print("SPI MODE "); tft.print(mode3 ? 3 : 0);
  Serial.printf("Draw complete: mode=%d color=%d\n",mode3 ? 3 : 0,step%3);
}

void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println("LCD_TEST_START: MOSI=13 CLK=14 DC=27 RST=33 CS=32");
  drawTest();
  lastChange = millis();
}

void loop() {
  if (millis()-lastChange >= 5000) {
    step = (step+1)%6;
    drawTest();
    lastChange = millis();
  }
}
