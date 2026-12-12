import math
import random
from collections import deque
from statistics import median

import cv2


def motion_position(gray, previous):
    mask = cv2.threshold(cv2.absdiff(gray, previous), 18, 255, cv2.THRESH_BINARY)[1]
    contours = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]
    regions = []
    for contour in contours:
        area = cv2.contourArea(contour)
        if 20 < area < 4800:
            x, y, width, height = cv2.boundingRect(contour)
            regions.append((area, x + width / 2, y + height / 2, width, height))
    if not regions:
        return None

    # A moving hand often leaves two separate edges in a frame difference.
    # Use their joint extent so a change in the larger edge cannot flip the target.
    area, cx, cy, width, height = max(regions)
    left, right = cx - width / 2, cx + width / 2
    top, bottom = cy-height/2, cy+height/2
    for size, x, y, w, h in regions:
        if size >= area * .15 and abs(y-cy) <= (height+h)/2 and abs(x-cx) <= 48:
            left = min(left, x-w/2)
            right = max(right, x+w/2)
            top = min(top, y-h/2)
            bottom = max(bottom, y+h/2)
    return (left + right) / 2, (top + bottom) / 2


class HandControl:
    def __init__(self,t):
        self.last=self.ping=t
        self.seen=t-10
        self.prev=None
        self.x=64
        self.targets = deque(maxlen=3)
        self.samples=[]
        self.anchor_at=t

    def move(self, center, t, dt):
        if center is None and t-self.seen >= .12:
            return
        if t-self.seen > .25:
            self.targets.clear()
        if center is not None:
            self.seen = t
            self.targets.append(max(15, min(113, 64+(80-center)*1.12)))
        if len(self.targets) < 2:
            return
        target = median(self.targets)
        if len(self.targets) == 3:
            first, middle, latest = self.targets
            previous_step = middle - first
            step = latest - middle
            # Follow a consistent sweep immediately, but reject isolated jumps.
            if previous_step * step > 0 and abs(step) <= 2*abs(previous_step):
                target = latest
        delta = target - self.x
        # Ignore tiny tremors. Follow deliberate sweeps with less lag.
        if abs(delta) <= 1.5:
            return
        speed = min(1., (abs(delta)-1.5)/15)
        response = .115 - .082*speed
        self.x += delta * (1-math.exp(-dt/response))

    def track(self,frame,t):
        dt=min(.12,max(0,t-self.last))
        self.last=t
        if frame is None:
            self.prev=None
            self.targets.clear()
            return
        self.samples.append(t)
        self.samples=self.samples[-31:]
        gray=cv2.GaussianBlur(cv2.cvtColor(cv2.resize(frame,(160,120)),cv2.COLOR_BGR2GRAY),(5,5),0)
        position = None
        if self.prev is not None:
            position = motion_position(gray, self.prev)
            self.move(position[0] if position else None, t, dt)
        # Compare across several frames so slow gestures still register.
        if self.prev is None or t-self.anchor_at>=.09:
            self.prev=gray
            self.anchor_at=t
        return position

    def fps(self):
        span=self.samples[-1]-self.samples[0] if self.samples else 0
        return round((len(self.samples)-1)/span,1) if span>0 else 0

class Stars(HandControl):
    protocol = 'STAR1'

    def __init__(self,t):
        super().__init__(t)
        self.star=random.choice((22,64,106))
        self.y=self.score=self.missed=0
        self.active=False

    def step(self,frame,t):
        dt=min(.12,max(0,t-self.last))
        self.track(frame,t)
        if frame is None:
            self.active=False
            self.seen=t-10
            return
        self.active=t-self.seen<2
        if self.active:
            self.y+=dt*min(42,18+self.score)
            if self.y>=44:
                if abs(self.x-self.star)<=17: self.score+=1
                else: self.missed+=1
                self.star=random.choice((22,64,106))
                self.y=0

    def state(self):
        return [round(self.x),self.star,round(self.y)+12,self.score,self.missed,int(self.active)]
