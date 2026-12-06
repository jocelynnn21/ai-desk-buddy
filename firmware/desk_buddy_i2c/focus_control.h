#pragma once
#include <stdint.h>

// Pure timing/state logic, shared by actual firmware and native regression tests.
class FocusControl {
 public:
  bool enabled = false;

  bool button(bool pressed, uint32_t now) {
    if (pressed != rawPressed) { rawPressed = pressed; changedAt = now; }
    if (pressed != stablePressed && uint32_t(now-changedAt) >= 35) {
      stablePressed = pressed;
      if (pressed) {
        enabled = !enabled;
        resetTimers();
        return true;
      }
    }
    return false;
  }

  void stop() { enabled = false; resetTimers(); }

  bool reminder(bool distracted, bool fresh, uint32_t now) {
    if (!enabled || !fresh || !distracted) { timing = false; return false; }
    if (!timing) { timing = true; since = now; }
    if (uint32_t(now-since) >= 5000 &&
        (!beeped || uint32_t(now-lastBeep) >= 30000)) {
      lastBeep = now; beeped = true; return true;
    }
    return false;
  }

 private:
  bool rawPressed = false, stablePressed = false, timing = false, beeped = false;
  uint32_t changedAt = 0, since = 0, lastBeep = 0;
  void resetTimers() { timing = false; beeped = false; }
};
