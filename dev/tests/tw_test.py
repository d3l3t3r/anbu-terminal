import os as _os; WBT = _os.environ.get("WBT", "/tmp/wbt")      # the work folder (run_tests.py gives every suite its own)
import sys,importlib.util,os,time; sys.path.insert(0,WBT)
from PIL import Image
import fakegame as fg
def load(argv=None):
    for k in ("BOT_HERO_TAPS","BOT_BOSS_TIMES","BOT_WB_RETURN"): os.environ.pop(k,None)
    sys.argv=argv or ["bot.py"]; spec=importlib.util.spec_from_file_location("tw"+str(time.time()),WBT+"/bot.py"); b=importlib.util.module_from_spec(spec); spec.loader.exec_module(b); return b
b=load(); R=[]
def check(n,c,e=""): R.append(bool(c)); print(("PASS " if c else "FAIL ")+n+(f"  [{e}]" if e else ""),flush=True)
D=b.bonus_decide
check("Sage Mode wins over everything",D(["Genjutsu [Healing Jutsu]","Ninjutsu [Sage Mode] Gains","Taijutsu [Strong Fist]"])[0]==1)
check("Izanagi wins over other Genjutsu",D(["Genjutsu [Healing Jutsu]","Taijutsu [x]","Genjutsu [Izanagi] revives"])[0]==2)
check("Sage Mode beats Izanagi",D(["Genjutsu [Izanagi]","Ninjutsu [Sage Mode]","Taijutsu [x]"])[0]==1)
check("OCR slip 'lzanagi' is still Izanagi",D(["Taijutsu [x]","Genjutsu [lzanagi]","Ninjutsu [y]"])[0]==1)
i,why=D(["Ninjutsu [Fire Ball]","Genjutsu [Healing Jutsu]","Taijutsu [Strong Fist]"]); check("no Sage Mode / Izanagi -> any Genjutsu (the middle one here)",i==1 and "Genjutsu" in why,why)
i,why=D(["Genjutsu [Healing Jutsu]","Ninjutsu [Fire Ball]","Genjutsu [Yin Healing Wound]"]); check("two Genjutsu -> the first",i==0)
i,why=D(["Ninjutsu [Fire Ball]","Taijutsu [Strong Fist]","Ninjutsu [Water]"]); check("scrolls but no Genjutsu -> the first scroll",i==0 and "first scroll" in why,why)
check("Bonus Ninja cards are not picked as a scroll when others exist",D(["Bonus Ninja +5%","Taijutsu [Strong Fist]","Bonus Ninja +9%"])[0]==1)
check("ordinary cards unchanged: Rage first",D(["ATK +12%","Rage +3%","ATK +20%"])[0]==1)
check("ordinary cards unchanged: highest ATK",D(["ATK +12%","HP +5%","ATK +20%"])[0]==2)
check("ordinary cards unchanged: first card when nothing matches",D(["HP +5%","DEF +3%","SPD +2%"])[0]==0)
check("text like the user's screenshot picks the left Genjutsu card",D(["Genjutsu [Healing Jutsu] At the start of battle, a random ally ...","Ninjutsu [Fire Ball] deals damage","Genjutsu [Yin Healing Wound] When HP drops below 30%"])[0]==0)
src=open(WBT+"/bot.py",encoding="utf-8").read()
check("no Refresh button, constant or tap left in bot.py",("TW_REFRESH" not in src) and ("TW_MAX_REFRESH" not in src))
shot=Image.open("/tmp/uploads_fx/1793807204115_image.png").convert("RGB").resize((1920,1080))
print("   user's screenshot: Friendly Reminder detected:",b._reminder_visible(shot),"| Select buttons also visible under it:",b._tw_select_visible(shot),flush=True)
print(f"\n{sum(R)}/{len(R)} checks passed",flush=True)
