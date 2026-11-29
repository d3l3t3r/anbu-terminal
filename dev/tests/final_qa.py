import os as _os; WBT = _os.environ.get("WBT", "/tmp/wbt")      # the work folder (run_tests.py gives every suite its own)
import sys,importlib.util,os,time,glob,datetime,math,io,struct; sys.path.insert(0,WBT)
from PIL import Image
import fakegame as fg
R=[]
def check(name,cond,extra=""):
    R.append(bool(cond)); print(("PASS " if cond else "FAIL ")+name+(f"  [{extra}]" if extra else ""))
def load(path,argv=None,env=None):
    for k in ("BOT_HERO_TAPS","BOT_BOSS_TIMES","BOT_WB_RETURN"): os.environ.pop(k,None)
    for k,v in (env or {}).items(): os.environ[k]=v
    sys.argv=argv or ["bot.py"]
    spec=importlib.util.spec_from_file_location("q"+str(abs(hash((path,tuple(argv or []),time.time())))),path); b=importlib.util.module_from_spec(spec); spec.loader.exec_module(b); return b
NEW=WBT+"/bot.py"
bot=load(NEW)
UP=fg.UP
def rs(f):
    im=Image.open(f).convert("RGB"); return im if im.size==(1920,1080) else im.resize((1920,1080))
# ---------------------------------------------------------------- 1) detectors: positives and false-positive scan
pos={"statistics":("/tmp/cb/g_2.png",bot._statistics_visible),"village":("/tmp/nav/dense/fire_trial/f_015.png",bot._village_visible),
     "lobby ready":("/tmp/wb/k_lobby.png",lambda im:bot._wb_lobby_state(im)=="ready"),"lobby closed":("/tmp/wb/k_victory_final.png",lambda im:bot._wb_lobby_state(im)=="closed"),
     "victory+Continue":("/tmp/wb/k_victory_continue.png",bot._wb_continue_visible),"auction popup":("/tmp/wb/k_popup.png",bot._auction_popup_visible),
     "Lost Tower (Solo)":(UP+"1793781233924_image.png",bot._losttower_visible),"cult floors":("/tmp/wb/k_cult_floors.png",bot._cult_main_visible)}
for n,(f,fn) in pos.items(): check(f"detector positive: {n}",fn(rs(f)))
files=[]
files+=sorted(glob.glob('/tmp/wb/k_*.png'))+sorted(glob.glob(UP+'*_image.png'))+sorted(glob.glob('/tmp/cb/wbf/f_*.png'))[::2]
for name in ("fire_trial","lightning_trial","hellish_trial","wind_trial","water_trial","bc","weekly_assault"): files+=sorted(glob.glob(f"/tmp/nav/dense/{name}/f_*.png"))[::3]
files+=sorted(glob.glob('/tmp/st/fr_*.png'))+sorted(glob.glob('/tmp/rk/*.png'))+sorted(glob.glob('/tmp/cb/d/f_*.png'))[::3]+sorted(glob.glob('/tmp/lt/d/f_*.png'))[::4]
exp={"statistics":{"g_2","culti"},"village":{"fire_trial","lightning_trial","hellish_trial","wind_trial","water_trial","bc","weekly_assault","k_village","k_village_end"}}
fp={n:[] for n in ("statistics","lobby","continue","popup","losttower")}
for f in files:
    im=rs(f); b=os.path.basename(f)
    if bot._statistics_visible(im) and "/cb/d/" not in f: fp["statistics"].append(b)
    if bot._wb_lobby_state(im) and not any(k in b for k in ("k_lobby","k_victory_final")) and "/nav/dense/" not in f and "/cb/wbf/" not in f: fp["lobby"].append(b)
    if bot._wb_continue_visible(im) and "k_victory_continue" not in b and "/cb/d/" not in f and "/cb/wbf/" not in f: fp["continue"].append(b)
    if bot._auction_popup_visible(im) and "k_popup" not in b and "/cb/wbf/" not in f and "1793807204115" not in b: fp["popup"].append(b)
    if bot._losttower_visible(im) and "1793781233924" not in b and "1793781258231" not in b and "/lt/d/" not in f: fp["losttower"].append(b)
check(f"false-positive scan on {len(files)} frames: statistics / lobby / continue / popup / Lost Tower",all(not v for v in fp.values()),str({k:v[:2] for k,v in fp.items() if v}))
# ---------------------------------------------------------------- 2) World Boss trip: every destination, every mode
def wb(dest,screen="fight"):
    b=fg.load_bot({"BOT_WB_RETURN":dest}); g=fg.Game(b,screen=screen); logs,r=fg.install(b,g)
    try: b.world_boss_routine({},900,[])
    finally: time.sleep=r
    return g
exp_dest={"cultivation":"cultivation","hellish":"hellish","wind":"wind","fire":"cultivation","water":"cultivation","lightning":"cultivation","blood":"blood","weekly":"weekly"}
res={d:wb(d).dest for d in exp_dest}
check("World Boss trip returns correctly to all 8 destinations (closed trials fall back to Cultivation)",res==exp_dest,str(res))
check("World Boss trip works from Pre-Battle and from the floor list",wb("cultivation","prebattle").dest=="cultivation" and wb("cultivation","floors").dest=="cultivation")
slot=(datetime.datetime.now()+datetime.timedelta(minutes=1)).strftime("%H:%M"); modes={}
for mode in (None,"story","blood","weekly","lost","callwind","tworld","ranked"):
    b=fg.load_bot({"BOT_BOSS_TIMES":slot,"BOT_WB_RETURN":"cultivation"},["bot.py"]+([mode] if mode else [])); g=fg.Game(b,screen="fight"); logs,r=fg.install(b,g); b.find_adb=lambda: "adb"
    class RR: stdout="connected to 127.0.0.1:16384"; stderr=""; returncode=0
    b.subprocess.run=lambda *a,**k: RR(); b.adb=lambda *a: RR(); cnt={"n":0}; orig=g.shot
    def shot(logs=logs,cnt=cnt,orig=orig):
        if any("Back on" in l for l in logs): cnt["n"]+=1
        if cnt["n"]>5: raise KeyboardInterrupt
        return orig()
    b.screenshot=shot
    try: b.main()
    except KeyboardInterrupt: pass
    finally: time.sleep=r
    modes[mode or "cultivation"]=any("World Boss over" in l for l in logs)
check("World Boss starts from all 8 modes",all(modes.values()),str(modes))
# ---------------------------------------------------------------- 3) loop behaviour on real/clip frames
def run_main(path,mode,frames,limit=None):
    b=load(path,["bot.py"]+([mode] if mode else [])); clock=[1000.0]; taps=[]; logs=[]; r=time.sleep
    time.sleep=lambda s: clock.__setitem__(0,clock[0]+s); b.time.time=lambda: clock[0]; it=iter(frames)
    def shot():
        clock[0]+=0.5
        try: return next(it)
        except StopIteration: raise KeyboardInterrupt
    b.screenshot=shot; b.tap=lambda p,wait=1.5: (taps.append(tuple(p)),clock.__setitem__(0,clock[0]+wait)); b._press=lambda x,y,h: taps.append(("press",x,y))
    b.log=lambda m: logs.append(m); b.find_adb=lambda: "adb"; b.read_daily_attempts=lambda img: 5
    class RR: stdout="connected to 127.0.0.1:16384"; stderr=""; returncode=0
    b.subprocess.run=lambda *a,**k: RR(); b.adb=lambda *a: RR()
    try: b.main()
    except (KeyboardInterrupt,SystemExit): pass
    finally: time.sleep=r
    return taps,logs
stat=Image.open("/tmp/cb/g_2.png").convert("RGB"); victory=Image.open("/tmp/cb/g_6.3.png").convert("RGB")
ok_all=True
for mode in (None,"story","blood","weekly","lost","callwind","tworld","ranked"):
    taps,_=run_main(NEW,mode,[stat,stat,victory]); ok_all&= (1599,122) in taps
check("Statistics window is closed in all 7 modes",ok_all)
fight,fight_b=fg.real_fight,fg.real_fight_b; bright=Image.open("/tmp/cb/wbf/f_209.png").convert("RGB"); pre=fg.K("prebattle2")
res=[]
for mode in (None,"lost","tworld"):
    taps,_=run_main(NEW,mode,[fight,fight_b,fight,fight_b,bright,fight,fight_b,fight,fight_b]); res.append(not any(isinstance(t,tuple) and t and t[0]=="press" for t in taps))
check("a single bright fight frame does not press Challenge (Cultivation, Lost Tower, Tsukuyomi)",all(res))
res=[]
for mode in (None,"lost","tworld"):
    taps,_=run_main(NEW,mode,[pre,pre,pre,pre]); res.append(any(isinstance(t,tuple) and t and t[0]=="press" for t in taps))
check("a real Pre-Battle is still pressed (Cultivation, Lost Tower, Tsukuyomi)",all(res))
solo=rs(UP+"1793781233924_image.png"); taps,logs=run_main(NEW,"lost",[solo]*6)
check("Lost Tower: Solo Mode screen -> Challenge pressed",any(isinstance(t,tuple) and t and t[0]=="press" for t in taps) and any("round 1" in l for l in logs))
lt=[Image.open(f).convert("RGB") for f in sorted(glob.glob("/tmp/lt/d/f_*.png"))]
b=load(NEW,["bot.py","lost"]); n=sum(1 for im in lt if b._battle_ui_visible(im) and b._skip_visible(im)); tot=sum(1 for im in lt if b._battle_ui_visible(im))
check("Skip button recognised in the Lost Tower recording (>= 70% of the fight frames)",tot>0 and n>=0.7*tot,f"{n}/{tot} fight frames")
# raw screenshot parse
src=fg.real_fight.convert("RGB").resize((1920,1080)); rgba=src.convert("RGBA").tobytes()
check("raw screencap parsed (12-byte and 16-byte header), bad data rejected",bot._raw_to_image(struct.pack("<III",1920,1080,1)+rgba) is not None and bot._raw_to_image(struct.pack("<IIII",1920,1080,1,0)+rgba) is not None and bot._raw_to_image(b"junk"*10) is None)
# ranked regression
b=load(NEW,["bot.py"]); L=lambda n: Image.open(f"/tmp/rk/{n}.png").convert("RGB").resize((1920,1080)); fail=Image.open(UP+"1793716007167_image.png").convert("RGB").resize((1920,1080))
F={n:L(n) for n in ("menu","match","vs","fight","fight2","black","fade","victory","menu2")}; clock=[1000.0]; r=time.sleep; b.time.time=lambda: clock[0]; time.sleep=lambda s: clock.__setitem__(0,clock[0]+s)
b.log=lambda m: None; b._press=lambda *a: None; b.tap=lambda p,wait=1.5: clock.__setitem__(0,clock[0]+wait)
seq=iter(["menu","match","vs","fight","fight2","black","fade","victory","menu2","match","vs","fight","fight2","FAIL","FAIL","menu2","menu2"])
b.screenshot=lambda: (clock.__setitem__(0,clock[0]+0.6) or (fail if (x:=next(seq))=="FAIL" else F[x])); reads=iter([2,0]); b.read_daily_attempts=lambda img: next(reads)
rl=b.RankedLoop()
while rl.step(): pass
time.sleep=r; check("Ranked Battle: 2 matches, 1 win, 1 fail",rl.victories==1 and rl.fails==1,rl.summary())
print(f"\nBOT/ENGINE: {sum(R)}/{len(R)} checks passed")
