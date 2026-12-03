#include "oled_display.h"
#include <stdio.h>
#include <string.h>
constexpr int BUZZER_PIN = 25;
constexpr bool BUZZER_PASSIVE = true;
constexpr int BUZZER_FREQUENCY_HZ = 2000;
bool displayReady = false;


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
  if (!displayReady) return;
  oled.clearDisplay();
  oled.setTextSize(1);
  oled.setCursor(0,0); oled.print("AI Desk Buddy / DEMO");
  oled.setTextSize(2);
  oled.setCursor(0,18);
  // Long status names do not fit 128 pixels at size 2.
  if (strlen(state) > 10) oled.setTextSize(1);
  oled.print(state);
  oled.setTextSize(1);
  oled.setCursor(0,43); oled.print("Score: "); oled.print(score); oled.print("%");
  oled.setCursor(0,55); oled.print("Uncalibrated score");
  oled.display();
}

void receiveLine() {
  char state[16]; int score, alert, end = 0;
  if (sscanf(line, "BUDDY1,%15[^,],%d,%d%n", state, &score, &alert, &end) != 3 ||
      line[end] != '\0' || score < 0 || score > 100 || (alert != 0 && alert != 1)) return;
  if (strcmp(state,"Focused") && strcmp(state,"Distracted") &&
      strcmp(state,"Absent") && strcmp(state,"Unknown")) return;
  lastMessage = millis(); connected = true;
  showStatus(state,score);
  if (strcmp(state,"Distracted")) silence();
  // A host-requested beep is one short pulse, with device-side cooldown too.
  if (alert && !strcmp(state,"Distracted") && displayReady && BUZZER_PIN >= 0 &&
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
  Serial.printf("I2C pins: SDA=%d SCL=%d\n", SDA, SCL);
  displayReady = startDisplay();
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
