#include "oled_display.h"
#include "focus_control.h"
constexpr int FOCUS_BUTTON_PIN = 27; // external normally-open switch to GND
FocusControl focus;
#include <stdio.h>
#include <string.h>
constexpr int BUZZER_PIN = 25;
constexpr bool BUZZER_PASSIVE = true;
constexpr int BUZZER_FREQUENCY_HZ = 2000;
bool displayReady = false;


char line[96];
size_t used = 0;
bool overflowed = false;
unsigned long lastMessage = 0, beepStart = 0;
bool connected = false, beeping = false;
char receivedState[16] = "Waiting";
int receivedScore = 0;
bool shownFocus = false;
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
  if (!strcmp(state, shownState) && score == shownScore && shownFocus == focus.enabled) return;
  shownFocus = focus.enabled;
  strncpy(shownState, state, sizeof(shownState)-1);
  shownScore = score;
  if (!displayReady) return;
  oled.clearDisplay();
  oled.setTextSize(1);
  oled.setCursor(0,0); oled.print(focus.enabled ? "FOCUS ON" : "FOCUS OFF / button");
  oled.setTextSize(2);
  oled.setCursor(0,18);
  // Long status names do not fit 128 pixels at size 2.
  if (focus.enabled && strlen(state) > 10) oled.setTextSize(1);
  oled.print(focus.enabled ? state : "Idle");
  oled.setTextSize(1);
  oled.setCursor(0,43);
  if (focus.enabled) { oled.print("Score: "); oled.print(score); oled.print("%"); }
  else oled.print(connected ? "Host connected" : "No host data");
  oled.setCursor(0,55); oled.print(focus.enabled ? "Press to stop" : "Press to start");
  oled.display();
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
  // A late message cannot bridge an unobserved interval.
  if (connected && millis()-lastMessage > 3000) focus.stop();
  lastMessage = millis(); connected = true;
  strcpy(receivedState, state); receivedScore = score;
  showStatus(receivedState,receivedScore);
  if (!focus.enabled || strcmp(state,"Distracted")) silence();
  // Parse alert for BUDDY1 compatibility; local focus policy owns reminder timing.

}

void setup() {
  Serial.begin(115200);
  pinMode(FOCUS_BUTTON_PIN, INPUT_PULLUP);
  if (BUZZER_PIN >= 0) { pinMode(BUZZER_PIN,OUTPUT); silence(); }
  Serial.printf("I2C pins: SDA=%d SCL=%d\n", SDA, SCL);
  displayReady = startDisplay();
  showStatus("Waiting",0);
  Serial.println("BUDDY_READY,1");
}

void loop() {
  if (focus.button(digitalRead(FOCUS_BUTTON_PIN) == LOW, millis())) {
    silence();
    Serial.printf("FOCUS1,%d\n",focus.enabled ? 1 : 0);
    showStatus(connected ? receivedState : "Waiting", connected ? receivedScore : 0);
  }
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
    connected = false; focus.stop(); silence(); showStatus("Disconnected",0);
  }
  bool shouldBeep = focus.reminder(!strcmp(receivedState,"Distracted"),
                                   connected && displayReady, millis());
  if (shouldBeep && BUZZER_PIN >= 0) {
    if (BUZZER_PASSIVE) tone(BUZZER_PIN, BUZZER_FREQUENCY_HZ);
    else digitalWrite(BUZZER_PIN,HIGH);
    beepStart = millis(); beeping = true;
  }

}
