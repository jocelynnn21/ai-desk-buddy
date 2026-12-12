#pragma once

// On a monochrome 128x64 OLED, small changes to the silhouette are readable
// from across a desk. Redraw only when a visible animation frame changes.
class BuddyFace {
  enum Pose { Neutral, Sleep, Blink, LookLeft, LookRight, Smile, Wink, Yawn, Peek, Hearts, Book };
  enum Action { Idle, BlinkOnce, BlinkTwice, ScanLeft, ScanRight, Grin, WinkOnce, YawnOnce, PeekOnce, Love, Read };
  Action action=Idle;
  Action previous=Idle;
  int rendered=-1;
  bool resting=false;
  unsigned long started=0, next=0;

  void schedule(unsigned long now) {
    next=now+(resting ? random(3600,8500) : random(2400,6100));
  }

  void openEyes(int pupilX,int pupilY,int height=30) {
    for(int x=38;x<=90;x+=52){
      oled.fillRoundRect(x-13,29-height/2,26,height,7,1);
      oled.fillCircle(x+pupilX,29+pupilY,5,0);
      oled.drawPixel(x+pupilX-1,28+pupilY,1);
    }
  }

  void draw(Pose pose, bool lookingDown) {
    oled.clearDisplay();
    oled.setTextSize(1);
    oled.setCursor(25,2);
    oled.print("AI Desk Buddy");
    switch(pose){
      case Hearts:
        for(int x=38;x<=90;x+=52){
          oled.fillCircle(x-6,26,8,1);oled.fillCircle(x+6,26,8,1);
          oled.fillTriangle(x-13,29,x+13,29,x,44,1);
        }
        oled.setCursor(44,52);oled.print("HI YOU!");
        break;
      case Book:
        openEyes(0,4,22);
        oled.drawRect(43,46,21,15,1);oled.drawRect(64,46,21,15,1);
        for(int y=50;y<=57;y+=4){oled.drawFastHLine(47,y,12,1);oled.drawFastHLine(68,y,12,1);}
        break;
      case Neutral: openEyes(0,lookingDown?5:0); break;
      case LookLeft: openEyes(-6,0); break;
      case LookRight: openEyes(6,0); break;
      case Peek: openEyes(0,-1,15); break;
      case Blink:
      case Sleep:
        for(int x=38;x<=90;x+=52) oled.drawFastHLine(x-11,31,22,1);
        if(pose==Sleep){
          oled.setTextSize(1); oled.setCursor(105,10); oled.print("z");
          oled.setCursor(113,2); oled.print("z");
        }
        break;
      case Smile:
        for(int x=38;x<=90;x+=52){
          oled.drawLine(x-11,31,x,22,1);
          oled.drawLine(x,22,x+11,31,1);
        }
        oled.drawLine(58,46,64,50,1);
        oled.drawLine(64,50,70,46,1);
        break;
      case Wink:
        oled.drawFastHLine(27,31,22,1);
        oled.fillRoundRect(77,14,26,30,7,1);
        oled.fillCircle(90,29,5,0);
        oled.drawPixel(89,28,1);
        break;
      case Yawn:
        openEyes(0,0,13);
        oled.fillRoundRect(59,42,10,13,4,1);
        break;
    }
    oled.display();
  }

 public:
  void react(char event,unsigned long now){
    action=event=='H'?Love:event=='B'?Read:event=='W'?WinkOnce:Grin;
    started=now;rendered=-1;
  }
  void enter(unsigned long now,bool paused) {
    action=Idle;
    resting=paused;
    rendered=-1;
    next=now+900;
  }

  void update(unsigned long now,bool paused,bool lookingDown) {
    if(resting!=paused) enter(now,paused);
    if(action==Idle && (long)(now-next)>=0){
      static const Action awake[]={BlinkOnce,BlinkTwice,ScanLeft,ScanRight,Grin,WinkOnce,YawnOnce};
      static const Action sleepy[]={PeekOnce,YawnOnce,Grin,PeekOnce,WinkOnce};
      do {
        action=resting?sleepy[random(0,sizeof(sleepy)/sizeof(*sleepy))]:
                       awake[random(0,sizeof(awake)/sizeof(*awake))];
      } while(action==previous);
      previous=action;
      started=now;
    }
    const unsigned long elapsed=now-started;
    const Pose idle=resting?Sleep:Neutral;
    Pose pose=idle;
    unsigned long length=0;
    switch(action){
      case Love: pose=Hearts; length=1800; break;
      case Read: pose=Book; length=2100; break;
      case BlinkOnce: pose=Blink; length=140; break;
      case BlinkTwice:
        pose=(elapsed<130 || elapsed>=320)?Blink:Neutral; length=450; break;
      case ScanLeft: pose=LookLeft; length=620; break;
      case ScanRight: pose=LookRight; length=620; break;
      case Grin: pose=Smile; length=760; break;
      case WinkOnce: pose=Wink; length=330; break;
      case YawnOnce: pose=Yawn; length=850; break;
      case PeekOnce: pose=Peek; length=540; break;
      case Idle: break;
    }
    if(action!=Idle && elapsed>=length){
      action=Idle;
      pose=idle;
      schedule(now);
    }
    const int frame=pose*2+(pose==Neutral && lookingDown);
    if(frame!=rendered){
      draw(pose,lookingDown);
      rendered=frame;
      Serial.print("FACE1,");
      Serial.println(static_cast<int>(pose));
    }
  }
};
