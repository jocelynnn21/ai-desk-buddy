#pragma once

// Music mode. The Pi listens and sends MUSIC1,<bpm>,<level 0-100>,<mic 0/1>.
// The face fills the top of the screen and the tempo line sits underneath.
//   below 70 BPM   CHILL   closed, blissful eyes that sway slowly
//   70 to 130 BPM  GROOVE  happy ^ ^ eyes that bounce on every beat
//   above 130 BPM  FIRE    flame eyes that shake hard on every beat
int musicBpm=0, musicLevel=0, musicRemaining=-2;
bool musicMic=false;
unsigned long musicStart=0;

const char* musicMood(int bpm){
  if(bpm<=0) return "LISTEN";
  if(bpm<70) return "CHILL";
  return bpm>130 ? "FIRE!" : "GROOVE";
}

// 0..999 position inside the current beat.
int beatPhase(unsigned long now){
  if(musicBpm<=0) return 0;
  unsigned long period=60000UL/musicBpm;
  return int((now-musicStart)%period*1000/period);
}

void drawNote(int x,int y){
  oled.fillCircle(x,y,2,1);
  oled.drawFastVLine(x+2,y-7,8,1);
  oled.drawLine(x+2,y-7,x+5,y-4,1);
}

// Notes drift up beside the face.
void floatingNotes(unsigned long now,int speed){
  for(int i=0;i<2;i++){
    int rise=int((now/speed+i*23)%40);
    int x=i ? 116 : 6;
    int y=44-rise;
    if(y>4) drawNote(x+((rise/6)%2),y);
  }
}

void drawFlame(int cx,int base,int height,unsigned long now,int seed){
  int flick=int((now/55+seed*3)%5)-2;
  int top=base-height+abs(flick);
  oled.fillCircle(cx,base-6,8,1);
  oled.fillTriangle(cx-8,base-8,cx+8,base-8,cx+flick,top,1);
  oled.fillTriangle(cx-8,base-4,cx-3,base-10,cx-11+flick,top+9,1);
  oled.fillTriangle(cx+8,base-4,cx+3,base-10,cx+11+flick,top+9,1);
  // Hollow inner flame
  oled.fillCircle(cx,base-4,3,0);
  oled.fillTriangle(cx-3,base-5,cx+3,base-5,cx-flick/2,base-5-height/2,0);
}

void chillFace(unsigned long now){
  // Slow sway, one full swing every two beats.
  int phase=beatPhase(now);
  int beatIndex=musicBpm>0 ? int((now-musicStart)/(60000UL/musicBpm)) : 0;
  float swing=sinf((beatIndex%2*1000+phase)*3.14159f/1000.0f);
  int dx=lroundf(4*swing);
  for(int x=38;x<=90;x+=52){
    // Closed, relaxed eyes: a soft U shape, drawn twice for weight.
    for(int i=-10;i<=10;i++){
      int y=21+(100-i*i)/18;
      oled.drawPixel(x+dx+i,y,1);
      oled.drawPixel(x+dx+i,y+1,1);
    }
    // Blush
    for(int k=-6;k<=2;k+=4) oled.drawLine(x+dx+k,35,x+dx+k+2,33,1);
  }
  // Gentle smile
  for(int i=-6;i<=6;i++){
    oled.drawPixel(64+dx+i,37+(36-i*i)/12,1);
    oled.drawPixel(64+dx+i,38+(36-i*i)/12,1);
  }
  floatingNotes(now,90);
}

void grooveFace(unsigned long now){
  int phase=beatPhase(now);
  // Jump up on the beat, then fall back.
  int lift=(1000-phase)*(1000-phase)/170000;
  int dy=-lift;
  int tilt=((now-musicStart)/(musicBpm>0?60000UL/musicBpm:1000))%2 ? 2 : -2;
  for(int x=38;x<=90;x+=52){
    // ^ ^ happy eyes
    oled.drawLine(x-11,28+dy,x,17+dy,1);oled.drawLine(x,17+dy,x+11,28+dy,1);
    oled.drawLine(x-11,29+dy,x,18+dy,1);oled.drawLine(x,18+dy,x+11,29+dy,1);
    oled.drawLine(x-11,30+dy,x,19+dy,1);oled.drawLine(x,19+dy,x+11,30+dy,1);
  }
  // Open grin
  oled.fillCircle(64+tilt,35+dy,7,1);
  oled.fillRect(56+tilt,27+dy,17,8,0);
  oled.drawFastHLine(57+tilt,35+dy,15,1);
  floatingNotes(now,45);
}

void fireFace(unsigned long now){
  int phase=beatPhase(now);
  int hit=phase<200 ? (200-phase)/40 : 0;
  int shake=hit ? ((now/30)%2 ? hit : -hit) : 0;
  int dy=-hit;
  drawFlame(38+shake,40+dy,30,now,0);
  drawFlame(90+shake,40+dy,30,now,1);
  // Shouting mouth
  oled.fillRoundRect(58+shake,40+dy,13,7,3,1);
  oled.fillRect(61+shake,42+dy,7,3,0);
  // Speed lines on the beat
  if(hit){
    for(int y=12;y<=36;y+=12){
      oled.drawFastHLine(0,y+shake,8,1);
      oled.drawFastHLine(120,y-shake,8,1);
    }
  }
}

void listenFace(unsigned long now){
  int look=int((now/700)%4);
  int px=look==1 ? -5 : look==3 ? 5 : 0;
  for(int x=38;x<=90;x+=52){
    oled.fillRoundRect(x-11,12,22,26,7,1);
    oled.fillCircle(x+px,25,4,0);
  }
}

void paintMusic(unsigned long now){
  oled.clearDisplay();
  oled.setTextSize(1);
  if(musicRemaining>0 || musicRemaining==-1){
    oled.setCursor(0,1);
    oled.print(musicRemaining==-1 ? "Analyzing..." : musicMic ? "Listening..." : "Waiting for mic");
    if(musicRemaining>0){
      oled.setTextSize(3);
      oled.setCursor(47,24);
      oled.printf("%ds",musicRemaining);
      oled.setTextSize(1);
    }
    present();
    return;
  }
  if(musicBpm<=0) listenFace(now);
  else if(musicBpm<70) chillFace(now);
  else if(musicBpm<=130) grooveFace(now);
  else fireFace(now);

  // Bottom strip: note icon, BPM, level bars and mood.
  oled.drawFastHLine(0,49,128,1);
  drawNote(3,61);
  oled.setCursor(12,54);
  if(musicRemaining==0 && musicBpm==0) oled.print("No clear beat");
  else if(musicRemaining==-2 && !musicMic) oled.print("MIC OFF");
  else if(musicBpm<=0){
    oled.print("Listening");
    for(int i=0;i<int((now/400)%4);i++) oled.print('.');
  }else oled.printf("%3d BPM",musicBpm);
  // Small equalizer driven by loudness and the beat.
  int phase=beatPhase(now);
  int pulse=musicBpm>0 ? (1000-phase)/250 : 0;
  for(int i=0;i<5 && musicBpm>0;i++){
    int h=1+musicLevel*(3+((i*7+now/90)%5))/100+(i%2 ? pulse : 0);
    h=min(h,12);
    oled.fillRect(66+i*4,63-h,3,h,1);
  }
  const char* label=musicMood(musicBpm);
  if(musicBpm>0){
    oled.setCursor(128-6*strlen(label),54);
    oled.print(label);
  }
  present();
}
