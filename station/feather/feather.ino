#include "oled_display.h"
#include "buddy_face.h"
#include "fishing.h"
#include "music.h"
#include <esp_random.h>
long wall=-1;
String mode="STATS";
String renderedMode;
BuddyFace face;
bool resting=false,lookingDown=false;
bool ready=false;
unsigned long last=0;
void acknowledge(){
  Serial.print("DISPLAY1,");
  Serial.println(mode);
}
void duration(int y,const char* label,unsigned long s){
  char out[40];
  snprintf(out,sizeof(out),"%-5s %02lu:%02lu:%02lu",label,s/3600,s/60%60,s%60);
  oled.setCursor(0,y); oled.print(out);
}
void waiting(){
  oled.clearDisplay(); oled.setTextSize(1);
  oled.setCursor(0,0); oled.print("AI Desk Buddy");
  oled.setCursor(0,18); oled.print("Waiting for Pi"); oled.display();
}
void setup(){
  Serial.begin(115200); Serial.setTimeout(80);
  randomSeed(esp_random());
  ready=startDisplay(); if(ready) waiting();
  Serial.println(ready ? "DISPLAY1,READY" : "DISPLAY1,INIT_FAILED");
}
int gx,gs,gy,gp,gm,ga;
bool playingFrame=false;
float paddleX=64;
unsigned long paddleAt=0;
unsigned long anchor,nextDraw,frames,totalUs,worst;
void paintGame(unsigned long now){
  unsigned long start=micros();
  // Interpolate between Pi samples at display refresh speed.
  unsigned long elapsedMs=now-paddleAt;
  paddleAt=now;
  paddleX+=(gx-paddleX)*(1.0f-expf(-float(elapsedMs)/24.0f));
  int x=lroundf(paddleX),s=gs,y=gy,points=gp,miss=gm,active=ga;
  if(active)y=min(56,y+int(min(100UL,now-anchor)*min(42,18+points)/1000));
      oled.clearDisplay(); oled.setTextSize(1); oled.setCursor(0,0);
      oled.printf("%s %d  MISS %d",active?"STAR":"WAVE",points,miss);
      oled.drawLine(s-3,y,s+3,y,1); oled.drawLine(s,y-3,s,y+3,1);
      oled.drawLine(s-2,y-2,s+2,y+2,1); oled.drawLine(s-2,y+2,s+2,y-2,1);
      oled.fillRect(x-14,61,29,3,1); oled.fillRect(x-14,57,2,5,1); oled.fillRect(x+13,57,2,5,1);
  present();
  unsigned long elapsed=micros()-start;
  frames++;totalUs+=elapsed;worst=max(worst,elapsed);
}
void loop(){
  static String pending;
  while(Serial.available()){
    char ch=Serial.read();
    if(ch!='\n'){if(pending.length()<128)pending+=ch;continue;}
    String line=pending;pending="";

    line.trim();
    if(line.startsWith("WALL,")){wall=line.substring(5).toInt();continue;}
    if(line=="MODE,STATS" || line=="MODE,CLOCK" || line=="MODE,EYES" || line=="MODE,DARK"){
      mode=line.substring(5);
    }
    if(line.startsWith("REACT,") && ready && mode=="EYES"){
      face.react(line.charAt(6),millis());face.update(millis(),resting,lookingDown);
      Serial.println("REACT1,OK");continue;
    }
    int x,s,y,points,miss,active;
    int hook,phase,selected,remaining,score,a,b,c;
    if(ready && sscanf(line.c_str(),"FISH1,%d,%d,%d,%d,%d,%d,%d,%d",
                       &hook,&phase,&selected,&remaining,&score,&a,&b,&c)==8){
      if(hook<0 || hook>127 || phase<0 || phase>4 || selected< -1 || selected>2)continue;
      last=millis();
      static unsigned long fishAckAt=0;
      if(renderedMode!="FISH" || last-fishAckAt>=1000){
        Serial.println("DISPLAY1,FISH");
        fishAckAt=last;
      }
      // Invalidate the page cache only when switching screens. Doing it on
      // every packet forced a slow full redraw 30 times per second.
      if(renderedMode!="FISH")valid=false;
      renderedMode="FISH";
      playingFrame=true;
      hookX=hook; fishPhase=phase; hooked=selected; timeLeft=remaining; fishScore=score;
      swimmers[0]=a; swimmers[1]=b; swimmers[2]=c;
      continue;
    }
    int bpm,level,mic,progress=-2;
    if(ready && sscanf(line.c_str(),"MUSIC1,%d,%d,%d,%d",&bpm,&level,&mic,&progress)>=3){
      last=millis();
      static unsigned long musicAckAt=0;
      if(renderedMode!="MUSIC" || last-musicAckAt>=1000){
        Serial.println("DISPLAY1,MUSIC");
        musicAckAt=last;
      }
      if(renderedMode!="MUSIC"){valid=false;musicStart=last;}
      bpm=constrain(bpm,0,300);
      // Keep the beat phase continuous unless the tempo really changes.
      if(abs(bpm-musicBpm)>3)musicStart=last;
      musicBpm=bpm;
      musicRemaining=constrain(progress,-2,7);
      musicLevel=constrain(level,0,100); musicMic=mic!=0;
      renderedMode="MUSIC";
      playingFrame=true;
      continue;
    }
    if(ready && sscanf(line.c_str(),"STAR1,%d,%d,%d,%d,%d,%d",&x,&s,&y,&points,&miss,&active)==6){
      if(renderedMode!="GAME"){playingFrame=false;valid=false;}
      last=millis();
      static unsigned long gameAckAt=0;
      if(renderedMode!="GAME" || last-gameAckAt>=1000){
        Serial.println("DISPLAY1,GAME");
        gameAckAt=last;
      }
      renderedMode="GAME";
      if(!playingFrame || y!=gy || active!=ga || points!=gp || miss!=gm) anchor=last;
      if(!playingFrame){paddleX=x;paddleAt=last;}
      gx=x;gs=s;gy=y;gp=points;gm=miss;ga=active;
      playingFrame=true;
      continue;
    }
    if(line=="PERF"){Serial.printf("PERF,%lu,%lu,%lu,%lu\n",frames,totalUs,worst,errors);continue;}
    static char focus[16]="";
    static unsigned long focused,phone,awayTime;
    static bool freshFocus=false;
    if(sscanf(line.c_str(),"FOCUS1,%15[A-Z_],%lu,%lu,%lu",focus,&focused,&phone,&awayTime)==4){
      freshFocus=true;
      continue;
    }
    char state[16]; unsigned long boot,up,down;
    if(sscanf(line.c_str(),"TIME1,%15[A-Z_],%lu,%lu,%lu",state,&boot,&up,&down)==4 && ready){
      last=millis();
      bool showFocus=freshFocus;
      freshFocus=false;
      playingFrame=false;valid=false;
      static unsigned long away=0;
      static bool asleep=false,wasDown=false;
      bool absent=!strcmp(state,"NO_FACE");
      bool here=!strcmp(state,"UP")||!strcmp(state,"DOWN");
      if(!absent)away=0;else if(!away)away=last;
      bool welcome=asleep && here;
      asleep=absent && last-away>=6000;
      resting=asleep || !strcmp(state,"PAUSED");
      lookingDown=!strcmp(state,"DOWN");
      if(mode=="EYES"){
        if(renderedMode!=mode) face.enter(last,resting);
        renderedMode=mode;
        face.update(last,resting,lookingDown);
        if(welcome)face.react('H',last);
        else if(lookingDown&&!wasDown)face.react('B',last);
        else if(here&&!lookingDown&&wasDown)face.react('G',last);
        wasDown=lookingDown;
        acknowledge();return;
      }
      renderedMode=mode;
      oled.clearDisplay(); oled.setTextSize(1);
      if(mode=="DARK"){oled.display();acknowledge();return;}
      if(mode=="CLOCK"){
        oled.setCursor(48,5);oled.print("CLOCK");
        if(wall<0){oled.setCursor(28,30);oled.print("Open panel");}
        else{
          char text[16];
          snprintf(text,sizeof(text),"%02ld:%02ld:%02ld",wall/3600,wall/60%60,wall%60);
          oled.setTextSize(2);oled.setCursor(16,26);oled.print(text);
        }
        oled.setTextSize(1);oled.display();acknowledge();return;
      }
      if(showFocus){
        oled.setCursor(0,0); oled.print(focus); oled.print(" / "); oled.print(state);
        duration(11,"FOCUS",focused);
        duration(22,"PHONE",phone);
        duration(33,"AWAY",awayTime);
        duration(44,"UP",up);
        duration(55,"DOWN",down);
        oled.display();acknowledge();return;
      }
      oled.setCursor(0,0); oled.print("AI Desk Buddy");
      oled.setCursor(0,11); oled.print(state);
      duration(25,"BOOT",boot); duration(38,"UP",up); duration(51,"DOWN",down);
      oled.display();acknowledge();
    }
  }
  if(last && millis()-last>5000){
    playingFrame=false;valid=false;last=0;renderedMode="";
    if(mode!="DARK") waiting();
  }
  if(last && mode=="EYES" && renderedMode=="EYES") face.update(millis(),resting,lookingDown);
  unsigned long now=millis();
  if(playingFrame && (long)(now-nextDraw)>=0){
    if(renderedMode=="FISH"){
      nextDraw=now+50;
      paintFishing(now);
    }else if(renderedMode=="MUSIC"){
      nextDraw=now+40;
      paintMusic(now);
    }else{
      nextDraw=now+16;
      paintGame(now);
    }
  }
  delay(playingFrame?1:5);
}
