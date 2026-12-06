#include <Adafruit_GFX.h>
#include <Adafruit_ST7789.h>
#include <stdio.h>
#include <string.h>
#include "hardware_config.h"

Adafruit_ST7789 tft(TFT_CS, TFT_DC, TFT_MOSI, TFT_SCLK, TFT_RST);
char line[96];
size_t used = 0;
bool overflowed = false;
unsigned long lastMessage = 0, beepStart = 0, lastBeep = 0;
bool connected = false, beeping = false, everBeeped = false;
char shownState[16] = "";
int shownScore = -1;

void silence() {
  if (BUZZER_PIN >= 0) {
    if (BUZZER_PASSIVE) noTone(BUZZER_PIN);
    else digitalWrite(BUZZER_PIN, LOW);
  }
  beeping = false;
}

void showStatus(const char *state, int score) {
  if (!strcmp(state, shownState) && score == shownScore) return;
  strncpy(shownState, state, sizeof(shownState)-1);
  shownScore = score;
  uint16_t color = !strcmp(state, "Focused") ? ST77XX_GREEN :
                   !strcmp(state, "Distracted") ? ST77XX_YELLOW : ST77XX_WHITE;
  tft.fillScreen(ST77XX_BLACK);
  tft.setTextWrap(false);
  tft.setTextSize(2);
  tft.setTextColor(ST77XX_CYAN);
  tft.setCursor(12, 20); tft.print("AI Desk Buddy");
  tft.setTextColor(color);
  tft.setCursor(12, 85); tft.print(state);
  tft.setTextColor(ST77XX_WHITE);
  tft.setCursor(12, 130); tft.print("Score: "); tft.print(score); tft.print("%");
  tft.setTextSize(1);
  tft.setCursor(12, 195); tft.print("Exploratory prediction");
  tft.setCursor(12, 212); tft.print("Not calibrated confidence");
}

void receiveLine() {
  // Diagnostic round trip; does not change display, buzzer or heartbeat state.
  if (!strncmp(line, "PING1,", 6)) {
    const char *token = line + 6;
    size_t length = strlen(token);
    if (length != 16 || strspn(token, "0123456789abcdef") != length) return;
    Serial.printf("PONG1,%s\n", token);
    return;
  }
  char state[16]; int score, alert, end = 0;
  if (sscanf(line, "BUDDY1,%15[^,],%d,%d%n", state, &score, &alert, &end) != 3 ||
      line[end] != '\0' || score < 0 || score > 100 || (alert != 0 && alert != 1)) return;
  if (strcmp(state,"Focused") && strcmp(state,"Distracted") &&
      strcmp(state,"Absent") && strcmp(state,"Unknown")) return;
  lastMessage = millis(); connected = true;
  showStatus(state,score);
  if (strcmp(state,"Distracted")) silence();
  // A host-requested beep is one short pulse, with device-side cooldown too.
  if (alert && !strcmp(state,"Distracted") && BUZZER_PIN >= 0 &&
      (!everBeeped || millis()-lastBeep >= 30000)) {
    if (BUZZER_PASSIVE) tone(BUZZER_PIN, BUZZER_FREQUENCY_HZ);
    else digitalWrite(BUZZER_PIN,HIGH);
    beepStart = lastBeep = millis();
    beeping = everBeeped = true;
  }
}

void setup() {
  Serial.begin(115200);
  if (BUZZER_PIN >= 0) { pinMode(BUZZER_PIN,OUTPUT); silence(); }
  tft.init(240,240, SPI_MODE3); // Common no-CS ST7789 modules need mode 3.
  tft.setRotation(TFT_ROTATION);
  showStatus("Waiting",0);
  Serial.println("BUDDY_READY,1");
}

void loop() {
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\r') continue;
    if (ch == '\n') {
      if (!overflowed) { line[used] = '\0'; receiveLine(); }
      used = 0; overflowed = false;
    } else if (!overflowed) {
      if (used < sizeof(line)-1) line[used++] = ch;
      else overflowed = true;
    }
  }
  if (beeping && millis()-beepStart >= 150) silence();
  if (connected && millis()-lastMessage > 3000) {
    connected = false; silence(); showStatus("Disconnected",0);
  }
}
