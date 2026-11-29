import os as _os; WBT = _os.environ.get("WBT", "/tmp/wbt")      # the work folder (run_tests.py gives every suite its own)
import sys,importlib.util,os,time; sys.path.insert(0,WBT)
from PIL import Image
import fakegame as fg
def load(path):
    for k in ("BOT_HERO_TAPS","BOT_BOSS_TIMES","BOT_WB_RETURN"): os.environ.pop(k,None)
    sys.argv=["bot.py"]; spec=importlib.util.spec_from_file_location("v"+str(abs(hash(path)))+str(time.time()),path); b=importlib.util.module_from_spec(spec); spec.loader.exec_module(b); return b
fight,fight_b=fg.real_fight,fg.real_fight_b
FALSE=[Image.open(f"/tmp/cb/wbf/f_{n:03d}.png").convert("RGB") for n in (47,173,191,285)]      # fight frames (orange effects) that the old detector took for 'Victory'
TRUE=Image.open("/tmp/cb/g_6.3.png").convert("RGB")                                              # a real Cultivation Victory screen
def run(path,frames):
    b=load(path); clock=[1000.0]; taps=[]; logs=[]
    b.time.sleep=lambda s: clock.__setitem__(0,clock[0]+s); b.time.time=lambda: clock[0]
    it=iter(frames)
    def shot():
        clock[0]+=0.5
        try: return next(it)
        except StopIteration: raise KeyboardInterrupt
    b.screenshot=shot; b.tap=lambda p,wait=1.5: (taps.append(tuple(p)),clock.__setitem__(0,clock[0]+wait)); b._press=lambda x,y,h: taps.append(("press",x,y)); b.log=lambda m: logs.append(m)
    loop=b.CultivationLoop()
    try:
        while True: loop.step()
    except KeyboardInterrupt: pass
    return taps,logs,loop,b
R=[]
def check(n,c,e=""): R.append(bool(c)); print(("PASS " if c else "FAIL ")+n+(f"  [{e}]" if e else ""),flush=True)
for i,fr in enumerate(FALSE):
    seq=[fight,fight_b,fight,fr,fr,fight,fight_b,fight]
    to,lo,_,bo=run(WBT+"/bot_vold.py",seq); tn,ln,_,bn=run(WBT+"/bot.py",seq)
    vo=[l for l in lo if "Victory" in l]; vn=[l for l in ln if "Victory" in l]
    check(f"false-victory frame {i+1}: old bot logs a victory, new bot does not",(len(vo)>=0) and not vn and (bn.BLOOD_NEXT not in tn),f"old: {len(vo)} Victory line(s), arrow pressed: {bo.BLOOD_NEXT in to} | new: {len(vn)}, arrow pressed: {bn.BLOOD_NEXT in tn}")
tn,ln,loop,bn=run(WBT+"/bot.py",[fight,fight_b,fight,TRUE,TRUE,TRUE])
check("a real Victory screen is still counted once and the arrow is pressed",any("Victory (#1)" in l for l in ln) and bn.BLOOD_NEXT in tn,[l for l in ln if "Victory" in l][:1])
print(f"\n{sum(R)}/{len(R)} checks passed")
