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

uint8_t displayAddress=0;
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
  displayAddress=address;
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

// Game, fishing and music frames go through present(). On SH1106 it pushes
// only changed bytes at 400 kHz, so a frame no longer blocks the serial
// reader for about 100 ms. Set valid=false after any full oled.display().
bool valid=false;
unsigned long errors=0;
#if OLED_USE_SH1106
uint8_t shadow[1024];
bool packet(uint8_t control,const uint8_t *bytes,int n){
  Wire.beginTransmission(displayAddress);
  Wire.write(control); Wire.write(bytes,n);
  return Wire.endTransmission()==0;
}
bool changedPages(){
  uint8_t *buf=oled.getBuffer();
  for(int page=0;page<8;page++){
    int lo=page*128,hi=lo+127;
    if(valid){
      while(lo<=hi && buf[lo]==shadow[lo])lo++;
      while(hi>=lo && buf[hi]==shadow[hi])hi--;
    }
    if(lo>hi)continue;
    int col=(lo%128)+2;
    uint8_t cmd[]={uint8_t(0xb0+page),uint8_t(col&15),uint8_t(0x10|(col>>4))};
    if(!packet(0,cmd,3))return false;
    while(lo<=hi){
      int n=min(28,hi-lo+1);
      if(!packet(0x40,buf+lo,n))return false;
      memcpy(shadow+lo,buf+lo,n);lo+=n;
    }
  }
  return true;
}
#endif
void present(){
#if OLED_USE_SH1106
  Wire.setClock(400000);
  valid=changedPages();
  Wire.setClock(100000);
  if(!valid){errors++;oled.display();}
#else
  oled.display();
#endif
}
