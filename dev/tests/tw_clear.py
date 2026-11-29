import os as _os; WBT = _os.environ.get("WBT", "/tmp/wbt")      # the work folder (run_tests.py gives every suite its own)
import sys,importlib.util,os,time,glob; sys.path.insert(0,WBT)
from PIL import Image
import fakegame as fg
def load(argv):
    for k in ("BOT_HERO_TAPS","BOT_BOSS_TIMES","BOT_WB_RETURN"): os.environ.pop(k,None)
    sys.argv=argv; spec=importlib.util.spec_from_file_location("clr"+str(time.time()),WBT+"/bot.py"); b=importlib.util.module_from_spec(spec); spec.loader.exec_module(b); return b
R=[]
def check(n,c,e=""): R.append(bool(c)); print(("PASS " if c else "FAIL ")+n+(f"  [{e}]" if e else ""),flush=True)
cleared=Image.open("/tmp/uploads_fx/1793808536262_image.png").convert("RGB").resize((1920,1080))
def run(frames,ocr_text,max_looks=40):
    bb=load(["bot.py","tworld"]); clock=[1000.0]; taps=[]; logs=[]
    bb.time.sleep=lambda s: clock.__setitem__(0,clock[0]+s); bb.time.time=lambda: clock[0]
    n=[0]
    def shot():
        clock[0]+=0.5; n[0]+=1
        if n[0]>max_looks: raise KeyboardInterrupt
        return frames[min(n[0]-1,len(frames)-1)]
    bb.screenshot=shot
    bb.ocr_lines=lambda im: ([{"text":ocr_text,"x":800,"y":50,"w":200,"h":30}] if ocr_text else [])
    bb.tap=lambda p,wait=1.5: taps.append(tuple(p)); bb._press=lambda *a: taps.append(("press",)+tuple(a)); bb.log=lambda m: logs.append(m); bb.find_adb=lambda: "adb"
    class RR: stdout="connected to 127.0.0.1:16384"; stderr=""; returncode=0
    bb.subprocess.run=lambda *a,**k: RR(); bb.adb=lambda *a: RR()
    ended="ran out of looks"
    try: bb.main(); ended="main() returned (clean stop)"
    except KeyboardInterrupt: pass
    except SystemExit as e: ended="SystemExit: "+str(e)[:40]
    return ended,n[0],taps,logs
bb=load(["bot.py","tworld"])
check("detector: the Cleared screen is recognised, the ordinary screens are not",bb._tw_cleared_visible(cleared) and not bb._tw_main_visible(cleared) and not bb._tw_select_visible(cleared))
ended,looks,taps,logs=run([cleared],"Cleared")
check("with OCR reading 'Cleared' -> stops on the first look with a clear message",ended.startswith("main() returned") and looks==1 and any("is cleared - nothing left to do" in l for l in logs) and not taps,f"{looks} look(s) | {[l for l in logs if 'cleared' in l.lower()][-1][:80]}")
ended,looks,taps,logs=run([cleared],"")
check("OCR gives nothing -> stops after 8 looks with the 'assuming it is cleared' message, nothing pressed",ended.startswith("main() returned") and looks==8 and any("assuming it is cleared" in l for l in logs) and not taps,f"{looks} looks")
ended,looks,taps,logs=run([cleared],"Select Bonus")
check("OCR reads some other banner text -> still stops only through the 8-look fallback",looks==8)
other=Image.new("RGB",(1920,1080),(40,20,30))
ended,looks,taps,logs=run([other],"",max_looks=40)
check("an ordinary unknown screen never stops the bot (old behaviour kept: warning, touches nothing)",ended=="ran out of looks" and not taps and any("Unknown screen" in l for l in logs),f"{looks} looks, warnings: {len([l for l in logs if 'Unknown' in l])}")
sel=Image.open("/tmp/uploads_fx/1793807204115_image.png").convert("RGB").resize((1920,1080))
check("the Friendly Reminder screenshot from before is not 'cleared'",not bb._tw_cleared_visible(sel))
# the real flow: Select Bonus -> pick -> cleared
files=[]
for f in sorted(glob.glob('/tmp/wb/k_*.png'))+sorted(glob.glob('/tmp/st/fr_*.png'))+sorted(glob.glob('/tmp/rk/*.png'))+sorted(glob.glob('/tmp/nav/dense/*/f_*.png'))[::7]+sorted(glob.glob('/tmp/lt/d/f_*.png'))[::5]+sorted(glob.glob('/tmp/cb/d/f_*.png'))[::5]:
    im=Image.open(f).convert("RGB"); files.append(im if im.size==(1920,1080) else im.resize((1920,1080)))
fp=[i for i,im in enumerate(files) if bb._tw_cleared_visible(im)]
check(f"no false 'cleared' on {len(files)} other frames",not fp,str(fp[:5]))
# 'see' tool names it
out=[]; bb.log=lambda m: out.append(m); bb.screenshot=lambda: cleared; bb.see_screen()
check("'What does the bot see?' names the screen",any("everything cleared" in o for o in out),out[0][:90] if out else "")
print(f"\n{sum(R)}/{len(R)} checks passed",flush=True)
