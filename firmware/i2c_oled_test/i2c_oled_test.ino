#include "oled_display.h"
bool ready = false;
unsigned long lastTick = 0;
unsigned int seconds = 0;

void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.printf("OLED_TEST SDA=%d SCL=%d\n",SDA,SCL);
  ready = startDisplay();
}
void loop() {
  if (millis()-lastTick < 1000) return;
  lastTick = millis();
  Serial.printf("Tick %u; init=%d\n",seconds,ready);
  if (ready) {
    oled.clearDisplay();
    oled.drawRect(0,0,128,64,1);
    oled.setTextSize(2); oled.setCursor(8,8); oled.print("OLED OK");
    oled.setTextSize(1); oled.setCursor(8,34);
    oled.print(OLED_USE_SH1106 ? "SH1106 test" : "SSD1306 test");
    oled.setCursor(8,48); oled.print("Seconds: "); oled.print(seconds);
    oled.display();
  }
  ++seconds;
}
