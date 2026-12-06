#include <cassert>
#include "../firmware/desk_buddy_i2c/focus_control.h"

static void press(FocusControl &f, uint32_t t) {
  assert(!f.button(true,t));
  assert(f.button(true,t+35));
  f.button(false,t+40); f.button(false,t+75);
}
int main() {
  FocusControl f;
  assert(!f.enabled);
  assert(!f.reminder(true,true,10000)); // off is silent even if host asks
  f.button(true,0); f.button(false,5); f.button(true,10);
  assert(!f.button(true,30)); assert(!f.enabled); // bounce
  assert(f.button(true,45)); assert(f.enabled);
  assert(!f.button(true,500)); assert(f.enabled); // hold does not repeat
  f.button(false,501); f.button(false,536);
  assert(!f.reminder(true,true,600));
  assert(!f.reminder(true,true,5599));
  assert(f.reminder(true,true,5600));
  assert(!f.reminder(true,true,5601));
  assert(f.reminder(true,true,35600));
  assert(!f.reminder(false,true,35601));
  assert(!f.reminder(true,true,35602));
  press(f,36000); assert(!f.enabled);
  assert(!f.reminder(true,true,50000));
  press(f,51000); assert(f.enabled);
  assert(!f.reminder(true,true,51100)); // new focus session starts fresh
  assert(f.reminder(true,true,56100));
  assert(!f.reminder(true,false,56101)); // invalid/stale data resets sustain
  f.stop(); assert(!f.enabled);
  press(f,60000); assert(f.enabled);
  assert(!f.reminder(true,true,0xfffffff0U));
  assert(f.reminder(true,true,uint32_t(0xfffffff0U+5000U))); // millis wrap
}
