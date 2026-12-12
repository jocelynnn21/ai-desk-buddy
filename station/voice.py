"""Offline English commands. Only the selected action leaves the recognizer."""
import ctypes as C, json, os, re, subprocess, select, time, threading
from pathlib import Path
ROOT=Path(__file__).resolve().parent
ALIASES={
'HOME':'home', 'MUSIC':'music',
'FISH':'fish|fishing|go fishing|let us fish|let us go fishing|fish tank|aquarium|cast a line|cast my line|catch fish|catch a fish|fishing time|play fishing|start fishing|start the fishing game',
'REEL':'reel|reel in|reel it in|pull|pull up|lift|hook it|catch it|pull it in|set the hook|strike|reel in the fish',
'PLAY':'game',
'END':'stop fishing|end fishing|quit fishing|exit fishing|leave fishing|stop the fishing game|exit the fishing game|quit the fishing game|stop game|stop the game|end game|end the game|exit game|exit the game|quit game|quit the game|stop stars|stop star catch',
'RESUME':'start|begin|resume|continue|go ahead|get started|start tracking|start counting|start studying|begin tracking|resume tracking|keep going|carry on|activate tracking|turn on tracking|start focus|start a session|start the timer|start monitoring|restart tracking|enable detection|start detection|back to work|track me',
'PAUSE':'pause|stop|hold on|take a break|stop tracking|pause tracking|stop counting|pause counting|end session|end the session|stop the timer|pause the timer|stop monitoring|disable detection|stop detection|turn off tracking|suspend tracking|pause detection|stop studying|pause focus|hold tracking|freeze tracking',
'STATS':'status|stats|statistics|summary|progress|report|overview|numbers|totals|my activity|my results|study report|session data|my progress|time breakdown|study time|time spent|how long|how am i doing|how did i do|how much time|session summary|show my stats|usage',
'CLOCK':'clock|time|current time|local time|what time|the time|time now|what is the time|what time is it|tell the time|show the clock|display the time|show the time|clock mode|time of day|wall clock|digital clock|what hour|hours and minutes|time please|time check|check the time',
'DARK':'sleep|go to sleep|screen off|display off|lights out|lights off|go dark|dark mode|blank screen|hide the display|turn off the screen|turn the screen off|turn off the display|turn the display off|switch off the screen|switch the screen off|good night|bedtime|sleep mode|black screen|dim the screen|rest your eyes',
'EYES':'wake|wake up|screen on|display on|lights on|eyes|show your face|show eyes|open your eyes|turn on the screen|turn the screen on|turn on the display|turn the display on|switch on the screen|switch the screen on|come back|good morning|wake the screen|wake the display|back to normal|face mode|wake buddy'}
# Count independent commands before adding optional polite or wake prefixes.
# Shared targets keep opposite actions symmetric.
GAME = ('the game|a game|the star game|star catch|the star catch game|'
        'the catching game|the mini game|the stars game|the game with stars|'
        'the star catcher|the shooting stars game|the falling stars game|the hand game|the waving game|the catch game')
TRACKING = ('tracking|focus tracking|phone detection|posture detection|'
            'activity tracking|time tracking|the timer|the focus timer|'
            'the study timer|my study session|the focus session|monitoring')
SCREEN = ('the screen|the display|the little screen|the main screen|'
          'the device screen|the buddy screen|the monitor|the panel|'
          'the front display|the desk display|your screen|your display')
SHOW = 'show|display|bring up|open|pull up|go to|switch to|show me|put up|let me see'
PATTERNS = {
    'FISH': [(SHOW, 'the aquarium|the fish tank|the fishing game|the fishing pond|the fishing screen|the fishing mode|the fish game|the fishing spot|the fishing lake|the fishing challenge|the virtual aquarium|the fishing scene|the fish pond|the fishing simulator'),
             ('play|start|launch|begin', 'fishing|the fishing game|the fish game')],
    'REEL': [('lift|raise|pull|pull up|bring up|draw up|reel in|pull in|bring in|haul in',
              'the line|my line|the fishing line|the hook|my hook|the fish|my fish|the catch|my catch|the bait|the lure')],
    'END': [
        ('stop|end|exit|quit|close|leave|finish|turn off|get out of|shut down', GAME),
        ('stop|quit|exit|end', 'playing|playing stars|game mode|catching stars'),
    ],
    'RESUME': [
        ('start|resume|begin|restart|continue|activate|enable|turn on', TRACKING),
        ('start|resume|continue|go back to', 'counting time|tracking my time|monitoring me|tracking my focus|watching my posture|studying'),
    ],
    'PAUSE': [
        ('stop|pause|suspend|disable|turn off|halt|end|freeze', TRACKING),
        ('stop|pause', 'counting time|tracking my time|monitoring me|tracking my focus|watching my posture|studying'),
    ],
    'STATS': [
        (SHOW, 'my stats|the statistics|the summary|my progress|my study report|my totals|the time breakdown|my activity|my results|the session report|my focus time|my phone time|my study time|the dashboard'),
        ('how long have i been', 'studying|working|using my phone|away'),
    ],
    'CLOCK': [
        (SHOW, 'the clock|the time|the current time|the local time|the digital clock|the wall clock|the clock screen|the time of day|clock mode|the clock display|the time screen'),
        ('tell me|give me|read out|check', 'the time|the current time|the local time|what time it is'),
    ],
    'DARK': [
        ('turn off|switch off|blank|darken|shut off|disable|black out', SCREEN),
        (SCREEN, 'off|to sleep'),
        ('enter|activate|switch to|go into', 'sleep mode|dark mode|screen off mode'),
    ],
    'EYES': [
        ('turn on|switch on|wake|light up|enable', SCREEN),
        (SHOW, 'your eyes|your face|the eyes|the face|the buddy face|the eyes screen|face mode|the animated eyes'),
    ],
}
SHORT = {
    'FISH':'fishing game|fishing mode|fish game|fishing pond',
    'REEL':'real in|real it in|lift the rod|raise the rod|pull the rod up|hook the fish',
    'END': 'stop music|stop the music|music off|quit|exit|finish|game over|finish playing|leave the game|return to work|game off|stop playing|done playing|back to tracking|leave game|end play|close game',
    'RESUME': 'restart|keep tracking|continue tracking|back to studying|begin counting|resume detection',
    'PAUSE': 'hold|break time|take five|pause monitoring|pause the study clock|stop for now',
    'STATS': 'stat|dashboard|results|breakdown|report card|focus time|phone time|away time|session time|time report|study stats|how much time have i spent',
    'CLOCK': 'clock face|clock screen|time now|time of day|what is the current time|what time is it now|tell me what time it is',
    'DARK': 'dark|blackout|blank|lights down|screen sleep|hide your eyes|close your eyes|close eyes|turn it off|display sleep',
    'EYES': 'face|awake|wake up buddy|open eyes|eyes on|buddy face|turn it on|wake yourself up|come alive',
}
for action, patterns in PATTERNS.items():
    phrases = dict.fromkeys((ALIASES[action] + '|' + SHORT[action]).split('|'))
    for starts, ends in patterns:
        for start in starts.split('|'):
            for end in ends.split('|'):
                phrases[start + ' ' + end] = None
    ALIASES[action] = '|'.join(phrases)

PREFIX=['','please','buddy','hey buddy','could you','can you','would you please','okay','desk buddy','now','please buddy','could you please']
def examples():
    for action,phrases in ALIASES.items():
        for phrase in phrases.split('|'):
            for prefix in PREFIX:yield action,(prefix+' '+phrase).strip()
def words(s):
    return re.findall("[a-z']+",s.lower().replace('’',"'").replace("what's","what is").replace("let's","let us"))
KEYS={tuple(words(p)):a for a,v in ALIASES.items() for p in v.split('|')}
FILL=set(words(' '.join(PREFIX)+' let us lets just really right now for me my some a an the could would you kindly want to i need is it can do that again today on off at this point please thanks thank tell show give switch turn make put into mode what are we our check display device computer camera tracking detection session studying timer study desk buddy'))
NEG=set(words("no not never cancel dont don't cannot can't shouldn't won't without isn't wasn't wouldn't doesn't didn't cant wont nope"))
# Ignore articles and polite interruptions inside commands as well as at the edges.
MEDIA = set('music song video movie podcast'.split())
OPTIONAL = set("a an the please kindly uh um".split())
HEARD = {'paws':'pause', 'thyme':'time', 'clocks':'clock', 'games':'game',
         'starts':'start', 'stopped':'stop', 'stops':'stop', 'quits':'quit'}
def normalized(tokens):
    return tuple(HEARD.get(w,w) for w in tokens if w not in OPTIONAL)

MATCHES = {}
for phrase, action in KEYS.items():
    key = normalized(phrase)
    if MATCHES.setdefault(key,action) != action:
        raise ValueError(f'Ambiguous voice command: {phrase}')
# Strip at most one known request prefix. The remaining utterance must
# match a complete command, including its target when one is spoken.
REQUEST_PREFIXES = sorted({normalized(words(p)) for p in PREFIX if normalized(words(p))},
                          key=len, reverse=True)
CONVERSATION = set("like love saw watched said says think want prefer bought cooked dinner yesterday tonight sky bright shining movie wish dish wishful finish first how about maybe talking about".split())
VOCAB = {word for phrase in KEYS for word in phrase} | FILL | NEG | OPTIONAL | MEDIA | set(HEARD) | CONVERSATION

def score(text):
    tokens = words(text)
    if NEG.intersection(tokens) or any(w.endswith("n't") for w in tokens):
        return 0, None
    command = normalized(tokens)
    action = MATCHES.get(command)
    if action is None:
        for prefix in REQUEST_PREFIXES:
            if command[:len(prefix)] == prefix:
                action = MATCHES.get(command[len(prefix):])
                if action:
                    break
    if action in ('HOME','MUSIC','PLAY') and tokens != [ALIASES[action]]:
        return 0, None
    return (2, action) if action else (0, None)

class Decoder:
    def __init__(self):
        lib=C.CDLL(str(ROOT/'libvosk.so'))
        P,S,I=C.c_void_p,C.c_char_p,C.c_int
        for name,result,args in [('set_log_level',None,[I]),('model_new',P,[S]),('model_find_word',I,[P,S]),('recognizer_new_grm',P,[P,C.c_float,S]),('recognizer_set_max_alternatives',None,[P,I]),('recognizer_accept_waveform',I,[P,S,I]),('recognizer_result',S,[P]),('recognizer_partial_result',S,[P]),('recognizer_final_result',S,[P]),('recognizer_reset',None,[P]),('recognizer_free',None,[P]),('model_free',None,[P])]:
            f=getattr(lib,'vosk_'+name);f.argtypes=args;f.restype=result;setattr(self,name,f)
        self.set_log_level(-1)
        self.model=self.model_new(os.fsencode(ROOT/'vosk-model-small-en-us-0.15'))
        if not self.model:raise RuntimeError('model')
        # Include acoustically confusable words and an unknown-speech path.
        vocabulary=VOCAB|set('paws pose cause stars starts starch stat static state stalk stock clothes lock block times thyme weak week awake asleep slip steep gin big in stared stopped stuff step weigh wait ways raise stay test best talk walk play weather random hello conversation'.split())
        valid=[w for w in sorted(vocabulary) if self.model_find_word(self.model,w.encode())>=0]
        valid_set=set(valid)
        phrases=[' '.join(k) for k in KEYS if len(k)>1 and set(k)<=valid_set]
        self.r=self.recognizer_new_grm(self.model,16000,json.dumps(valid+phrases+['[unk]']).encode())
        if not self.r:raise RuntimeError('decoder')
        self.recognizer_set_max_alternatives(self.r,4)
        self.partial_bytes=0
        self.early_action=None
        self.full=self.r
        # During music, constrain decoding to the interrupts and competing sounds.
        # Both recognizers share one acoustic model and one microphone stream.
        interrupts=['home','quit','exit','sleep','go to sleep','screen off','slip','sheep','stop music','stop the music','music off','phone','hold','hope','oh',
                    'no','music','going home','go home','[unk]']
        self.interrupt=self.recognizer_new_grm(self.model,16000,json.dumps(interrupts).encode())
        if not self.interrupt:
            self.recognizer_free(self.full)
            self.model_free(self.model)
            raise RuntimeError('interrupt decoder')
        self.recognizer_set_max_alternatives(self.interrupt,4)
    def choose(self,data):
        alts=json.loads(data).get('alternatives',[])
        if not alts:return None
        primary = alts[0]
        action = score(primary['text'])[1]
        # Close acoustic scores on these short words are unreliable.
        confusable = {'star', 'stars', 'start', 'starts', 'stats', 'stat'}
        if primary['text'].strip() in confusable and 'confidence' in primary:
            for other in alts[1:]:
                if (other['text'].strip() in confusable
                        and score(other['text'])[1] != action
                        and primary['confidence'] - other.get('confidence', float('-inf')) < 1):
                    return None
        return action
    def feed(self,data,interrupts_only=False):
        active=self.interrupt if interrupts_only else self.full
        if self.r!=active:
            self.r=active
            self.recognizer_reset(active)
            self.early_action=None
            self.partial_bytes=0
        if self.recognizer_accept_waveform(self.r,data,len(data))==1:
            action=self.choose(self.recognizer_result(self.r))
            already_sent=self.early_action
            self.early_action=None
            self.partial_bytes=0
            return None if already_sent else action
        self.partial_bytes+=len(data)
        if self.partial_bytes>=2400:
            self.partial_bytes=0
            partial=json.loads(self.recognizer_partial_result(self.r)).get('partial','')
            early={'home':'HOME','exit':'END','quit':'END'}.get(partial.strip())
            if early and self.early_action is None:
                self.early_action=early
                return early
    def close(self):
        self.recognizer_free(self.interrupt);self.recognizer_free(self.full);self.model_free(self.model)

class Listener:
    def __init__(self,stop,commands):
        # Panel mute lasts until the service restarts.
        self.enabled=True
        self.busy=False
        self.music=None
        self.last='';self.state='off';self.stop=stop;self.commands=commands
        threading.Thread(target=self.run,daemon=True).start()
    def run(self):
        dec=None
        last_error=None
        try:
            while not self.stop.is_set():
                if not self.enabled:
                    self.state='suspended' if self.enabled else 'off'
                    self.stop.wait(.15);continue
                try:
                    self.state='loading'
                    if not dec:dec=Decoder()
                    dec.recognizer_reset(dec.r)
                    dec.early_action=None
                    dec.partial_bytes=0
                    with subprocess.Popen(['arecord','-q','-D','plughw:CARD=Camera,DEV=0','-t','raw','-f','S16_LE','-c','1','-r','16000'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as p:
                        try:
                            while self.enabled and not self.stop.is_set():
                                if not select.select([p.stdout],[],[],.2)[0]:continue
                                data=os.read(p.stdout.fileno(),1280)
                                if not data:raise RuntimeError('audio')
                                if self.state!='listening':
                                    print('Offline voice commands ready',flush=True)
                                    last_error=None
                                self.state='listening'
                                tracker=self.music
                                if tracker is not None:
                                    try: tracker.feed(data)
                                    except Exception as e:
                                        print('Music listener error:',e,flush=True)
                                        self.music=tracker=None
                                action=dec.feed(data,tracker is not None or self.busy)
                                if action and self.enabled and (action in ('HOME','END','DARK','MUSIC') or not self.busy):
                                    self.commands.put('VOICE_'+action)
                        finally:p.terminate()
                except Exception as e:
                    self.state='error: '+str(e)[:70]
                    if self.state!=last_error:
                        print('Voice input unavailable, retrying:',e,flush=True)
                        last_error=self.state
                    self.stop.wait(2)
        finally:
            if dec:dec.close()
