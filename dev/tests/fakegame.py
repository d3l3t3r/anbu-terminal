import os as _os; WBT = _os.environ.get("WBT", "/tmp/wbt")      # the work folder (run_tests.py gives every suite its own)
import importlib.util, os, sys, time, math
from PIL import Image, ImageEnhance
import numpy as np

def load_bot(env=None, argv=None):
    for k in ("BOT_HERO_TAPS","BOT_BOSS_TIMES","BOT_WB_RETURN","BOT_WB_TAPS"): os.environ.pop(k,None)
    for k,v in (env or {}).items(): os.environ[k]=v
    sys.argv = argv or ["bot.py"]
    spec=importlib.util.spec_from_file_location("botw%d"%id(env), WBT+"/bot.py"); b=importlib.util.module_from_spec(spec); spec.loader.exec_module(b); return b

def K(n): return Image.open(f"/tmp/wb/k_{n}.png").convert("RGB")
UP="/tmp/uploads_fx/"
real_fight=Image.open(UP+"1793715998819_image.png").convert("RGB").resize((1920,1080))         # Ranked fight (real screenshot): battle UI
real_fight_b=real_fight.copy(); a=np.asarray(real_fight_b).astype(int); a[200:900,300:1500]=np.clip(a[200:900,300:1500]+70,0,255); real_fight_b=Image.fromarray(a.astype("uint8"))
real_victory=Image.open(UP+"1793715991790_image.png").convert("RGB").resize((1920,1080))       # real Victory screen without a Continue button
def D(name,t): return Image.open(f"/tmp/nav/dense/{name}/f_{int(round(t*4))+1:03d}.png").convert("RGB")
NEW={"village":D("fire_trial",3.5),"village_end":D("fire_trial",4.0),"cards":D("fire_trial",5.0),"cards_toast":D("fire_trial",6.75),
     "hellish_floors":D("hellish_trial",5.5),"wind_floors":D("wind_trial",9.0),"squad":D("bc",4.0),"blood_first":D("bc",5.5),"weekly_first":D("weekly_assault",6.5),
     "realm1":D("fire_trial",1.5),"realm2":D("fire_trial",2.0)}
FRAMES={"fight":[real_fight,real_fight_b],"pause":[K("pause")],"floors":[K("cult_floors")],"hellish_floors":[K("hellish_floors")],
        "cards":[K("cards")],"village":[K("village")],"village_end":[K("village_end")],"realm1":[K("realm1")],"realm2":[K("realm2")],
        **{k:[v] for k,v in NEW.items()},
        "lobby_ready":[K("lobby")],"lobby_closed":[K("victory_final")],"prebattle":[K("prebattle2")],"vs":[K("wb_vs")],
        "victory_continue":[K("victory_continue")],"popup":[K("popup")],"victory_final":[real_victory]}

# the 3-card Squad Assembly (2026-11 game update): a real capture with The Infinite Trial locked, and the same picture with its card
# frame painted cream (how an open card looks is NOT verified: no capture of it yet)
SQ3={"blood":(310,520),"infinite":(968,520),"weekly":(1625,520)}
def _squad3_open():
    im=Image.open("/tmp/squad/squad3_locked.png").convert("RGB"); a=np.asarray(im).copy()
    for x0 in (632,1290): a[120:940,x0:x0+16]=(246,226,212)
    return Image.fromarray(a)
if os.path.exists("/tmp/wind/main_ticked.png"):                 # Call of the Wind and Lost Tower main screens (real captures)
    FRAMES["wind_main"]=[Image.open("/tmp/wind/main_ticked.png").convert("RGB")]; FRAMES["lost_main"]=[Image.open("/tmp/wind/lost_tower.png").convert("RGB")]
if os.path.exists("/tmp/squad/squad3_locked.png"):
    FRAMES["squad3"]=[Image.open("/tmp/squad/squad3_locked.png").convert("RGB")]; FRAMES["squad3_open"]=[_squad3_open()]

class Game:
    """A tiny model of the game: the screen changes when the bot taps the right spot."""
    def __init__(self, bot, screen="fight", attacks_to_win=3, boss_alive_at_start=True, fight_len=4, start_delay=0):
        self.bot=bot; self.screen=screen; self.attacks=0; self.won=False; self.fight_shots=0; self.frame_i=0
        self.attacks_to_win=attacks_to_win; self.fight_len=fight_len; self.alive=boss_alive_at_start; self.clock=1000.0
        self.start_delay=start_delay; self.t_lobby=None
        self.taps=[]; self.log=[]; self.page=1; self.dest=None
        self.squad_screen="squad"; self.infinite_opens=True; self.infinite_taps=0     # squad = 2 cards; squad3 / squad3_open = 3 cards
    def near(self,p,q,r=70): return math.hypot(p[0]-q[0],p[1]-q[1])<=r
    def tap(self,p):
        B=self.bot; s=self.screen; self.taps.append((round(self.clock-1000,1),s,tuple(p)))
        if s in ("fight","fight_wb") and self.near(p,B.PAUSE): self.screen="pause"
        elif s=="prebattle" and self.near(p,B.BACK): self.screen="floors"
        elif s=="pause" and self.near(p,B.EXIT): self.screen="floors"
        elif s in ("floors","hellish_floors","wind_floors") and self.near(p,B.BACK): self.screen="cards"
        elif s=="cards" and self.near(p,B.BACK): self.screen="village"
        elif s in ("cards","cards_toast") and any(self.near(p,B.TRIAL_CARDS[k]) for k in B.TRIAL_CARDS):
            k=[k for k in B.TRIAL_CARDS if self.near(p,B.TRIAL_CARDS[k])][0]
            if k in ("cultivation","hellish","wind"): self.dest=k; self.screen={"cultivation":"floors","hellish":"hellish_floors","wind":"wind_floors"}[k]
            else: self.screen="cards_toast"          # closed today: "Not available"
        elif s in ("village","village_end") and self.near(p,B.HOME_SQUAD_ASSEMBLY): self.screen=self.squad_screen
        elif s in ("blood_first","weekly_first") and self.near(p,B.BACK): self.screen=self.squad_screen          # first screen -> Squad Assembly
        elif s in ("squad","squad3","squad3_open") and self.near(p,B.BACK): self.screen="village"
        elif s=="squad" and self.near(p,getattr(B,"SQUAD_CARDS_2",B.SQUAD_CARDS)["blood"]): self.dest="blood"; self.screen="blood_first"
        elif s=="squad" and self.near(p,getattr(B,"SQUAD_CARDS_2",B.SQUAD_CARDS)["weekly"]): self.dest="weekly"; self.screen="weekly_first"
        elif s in ("squad3","squad3_open") and self.near(p,SQ3["blood"]): self.dest="blood"; self.screen="blood_first"
        elif s in ("squad3","squad3_open") and self.near(p,SQ3["weekly"]): self.dest="weekly"; self.screen="weekly_first"
        elif s=="squad3_open" and self.near(p,SQ3["infinite"]) and self.infinite_opens: self.dest="infinite"; self.screen="blood_first"
        elif s in ("squad3","squad3_open") and self.near(p,SQ3["infinite"]): self.infinite_taps+=1      # locked: a toast, nothing opens
        elif s in ("village","village_end") and self.near(p,B.HOME_CULTIVATION_TRIP): self.screen="cards"
        elif s in ("village","village_end") and self.near(p,B.HOME_REALM_ADVENTURE): self.screen="realm1"
        elif s=="realm1" and self.near(p,B.REALM_NEXT_PAGE): self.screen="realm2"
        elif s=="realm1" and hasattr(B,"REALM_PLACES") and self.near(p,B.REALM_PLACES["lost"][1]): self.dest="lost"; self.screen="lost_main"
        elif s=="realm2" and hasattr(B,"REALM_PLACES") and self.near(p,B.REALM_PLACES["callwind"][2]): self.dest="callwind"; self.screen="wind_main"
        elif s in ("lost_main","wind_main") and self.near(p,B.BACK): self.screen="realm1"
        elif s=="realm1" and self.near(p,B.BACK): self.screen="village_end"
        elif s=="realm2" and self.near(p,B.REALM_LEAF_DEFENSE):
            self.screen="lobby_ready" if (self.alive and self.clock>=1000+self.start_delay) else "lobby_closed"
        elif s=="realm2" and self.near(p,B.BACK): self.screen="village_end"
        elif s=="lobby_ready" and self.near(p,B.WB_LOBBY_CHALLENGE): self.screen="prebattle"
        elif s in ("lobby_ready","lobby_closed") and self.near(p,B.BACK): self.screen="realm2"
        elif s=="prebattle" and self.near(p,B.PREBATTLE_CHALLENGE): self.screen="fight_wb"; self.fight_shots=0; self.attacks+=1
        elif s=="victory_continue" and self.near(p,B.WB_CONTINUE): self.screen="prebattle"
        elif s=="popup" and self.near(p,B.WB_POPUP_CANCEL): self.screen="victory_final"
        elif s=="victory_final" and self.near(p,B.WB_BLANK): self.screen="lobby_closed"; self.alive=False
    def shot(self):
        self.clock+=0.6
        if self.screen=="fight_wb":
            self.fight_shots+=1
            if self.fight_shots>self.fight_len:
                if self.attacks>=self.attacks_to_win: self.screen="popup"
                else: self.screen="victory_continue"
        if (self.screen=="lobby_closed" and self.alive and self.clock>=1000+self.start_delay): self.screen="lobby_ready"   # the boss starts
        name="fight" if self.screen=="fight_wb" else self.screen
        if name not in FRAMES: name="vs"
        fr=FRAMES[name]; self.frame_i+=1
        return fr[self.frame_i%len(fr)]

def install(bot, game):
    realsleep=time.sleep
    def sleep(s): game.clock+=s
    time.sleep=sleep
    bot.time.time=lambda: game.clock
    bot.screenshot=game.shot
    bot.tap=lambda p,wait=1.5: (game.tap(p), setattr(game,"clock",game.clock+wait))
    bot._press=lambda x,y,h: game.tap((x,y))
    logs=[]; bot.log=lambda m: logs.append(f"[{game.clock-1000:6.1f}s] {m}")
    return logs, realsleep
