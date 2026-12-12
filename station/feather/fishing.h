#pragma once

// Signed fish coordinates carry direction. The Pi decides when a catch counts.
int hookX, fishPhase, hooked, timeLeft, fishScore, swimmers[3];

void drawFish(int x,int y,int species,int direction,unsigned long now){
  int tail=x-direction*6;
  int spread=((now/170+species)%2)?3:2;
  oled.fillTriangle(tail,y,x-direction*9,y-spread,x-direction*9,y+spread,1);
  oled.fillCircle(x,y,species==1?4:3,1);
  oled.fillTriangle(x-direction*6,y,x,y-3,x,y+3,1);
  oled.drawPixel(x+direction,y-1,0);
  if(species==1){
    oled.drawFastVLine(x-direction*2,y-2,5,0);
    oled.drawFastVLine(x,y-3,6,0);
  }
  if(species==2){
    oled.drawLine(x-3,y-6,x+3,y-6,1);
    for(int dx=-3;dx<=3;dx+=3)oled.drawPixel(x+dx,y-7,1);
  }
}

void paintFishing(unsigned long now){
  const char* hints[]={"AIM","HOLD","","CAUGHT","ESCAPED"};
  oled.clearDisplay();
  oled.setTextSize(1);
  oled.setCursor(0,0);
  oled.print(hints[fishPhase]);
  oled.setCursor(86,0);
  oled.printf("%d PT",fishScore);
  if(fishPhase==2)oled.drawFastHLine(0,9,128*timeLeft/100,1);
  for(int x=0;x<128;x+=8)oled.drawFastHLine(x,12+((x/8+now/400)%2),5,1);
  for(int x=3;x<128;x+=17){
    int sway=((now/350+x)%3)-1;
    oled.drawLine(x,63,x+sway,56-x%4,1);
    oled.drawLine(x,62,x-3,59,1);
    oled.drawPixel(x+5,63,1);
    oled.drawCircle(x+4,58-((now/130+x)%41),1,1);
  }
  int depth=hooked<0?38:23+14*hooked;
  if(fishPhase==3)depth=17+(depth-17)*timeLeft/100;
  oled.drawFastVLine(hookX,11,depth-10,1);
  oled.fillRect(hookX-2,11,5,4,1);
  oled.drawLine(hookX,depth,hookX-2,depth+2,1);
  oled.drawLine(hookX-2,depth+2,hookX-4,depth,1);
  for(int i=0;i<3;i++){
    int y=23+14*i+int(1.7f*sinf(now*.003f+i));
    if(i==hooked && (fishPhase==2 || fishPhase==3))y=depth;
    drawFish(abs(swimmers[i]),y,i,swimmers[i]>0?1:-1,now);
  }
  present();
}
