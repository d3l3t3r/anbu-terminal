import os as _os; WBT = _os.environ.get("WBT", "/tmp/wbt")      # the work folder (run_tests.py gives every suite its own)
"""World Boss: a mode started more than 15 minutes after the boss time is not pulled into the World Boss. The times are the user's own
(PC clock), never a fixed 22:00.  Expected: 'N/N checks passed'.   Usage: python3 wb_late_test.py [another bot.py to compare, e.g. the old one]"""
import os, sys, types, datetime, importlib.util, time
sys.path.insert(0, WBT)
R = []
def check(n, c, e=""):
    R.append(bool(c)); print(("PASS " if c else "FAIL ") + n + (f"  [{e}]" if e else ""), flush=True)
def load(path, boss):
    os.environ["BOT_BOSS_TIMES"] = boss; os.environ.pop("BOT_HERO_TAPS", None); sys.argv = ["bot.py"]
    spec = importlib.util.spec_from_file_location("wl" + str(abs(hash((path, boss)))) + str(time.time()), path)
    b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b)
    class FakeDT(datetime.datetime):
        value = None
        @classmethod
        def now(cls, tz=None): return cls.value
    b.datetime = types.SimpleNamespace(datetime=FakeDT, timedelta=datetime.timedelta)
    b.logs = []; b.log = lambda m: b.logs.append(m)
    return b, FakeDT
def at(FakeDT, hh, mm, plus=0):
    FakeDT.value = datetime.datetime(2026, 11, 6, hh, mm) + datetime.timedelta(minutes=plus)
def slot_at(b, FakeDT, boss_hm, offset_min, schedule=None):
    """Is a slot due `offset_min` minutes after the boss time hh:mm? (fresh schedule unless one is given)"""
    at(FakeDT, *boss_hm, plus=offset_min)
    return (schedule or b.WorldBossSchedule()).due()
new = os.path.join(WBT, "bot.py"); old = sys.argv[1] if len(sys.argv) > 1 else None
if old:
    b, F = load(old, "14:00,22:00")
    check("the OLD bot still goes to the boss at 22:24 (the user's case)", slot_at(b, F, (22, 0), 24) == (21, 59))
for boss in ("14:00,22:00", "09:30,17:30", "03:05,19:45", "22:00"):
    b, F = load(new, boss)
    times = [tuple(int(x) for x in t.split(":")) for t in boss.split(",")]
    for hm in times:
        start = (datetime.datetime(2026, 11, 6, *hm) - datetime.timedelta(minutes=1))
        want = (start.hour, start.minute)
        res = {o: slot_at(b, F, hm, o) for o in (-3, -1, 0, 10, 14, 15, 16, 24, 29, 60)}
        ok = (res[-3] is None and res[-1] == want and res[0] == want and res[10] == want and res[14] == want
              and res[15] is None and res[16] is None and res[24] is None and res[29] is None and res[60] is None)
        check(f"boss {hm[0]:02d}:{hm[1]:02d} (from '{boss}'): due from 1 min before until 14 min after, never from 15 min after", ok, str({k: v for k, v in res.items() if v is not None and k >= 14 or k == 15}))
b, F = load(new, "14:00,22:00")
check("the user's case: a mode started at 22:24 with the boss at 22:00 is NOT sent to the World Boss", slot_at(b, F, (22, 0), 24) is None)
check("... and the log says why, once: 'World Boss 22:00 started 24 min ago - too late, skipping it'", b.logs == ["World Boss 22:00 started 24 min ago - too late, skipping it"], str(b.logs))
sch = b.WorldBossSchedule(); at(F, 22, 24); sch.due(); sch.due(); at(F, 22, 25); sch.due()
check("the line is not repeated on every look", sum("too late" in l for l in b.logs) == 2, "one per schedule that looked")   # 2 = the line above + this schedule's single line
b, F = load(new, "14:00,22:00")
at(F, 3, 0); sch = b.WorldBossSchedule()
check("hours after the boss: no line, no trip", sch.due() is None and not b.logs)
sch = b.WorldBossSchedule(); at(F, 21, 59); first = sch.due(); second = sch.due()
check("a due slot is handled once, not twice", first == (21, 59) and second is None)
calls = []; b.world_boss_routine = lambda configs, secs, order: calls.append(1)
at(F, 22, 24); b.wb_check(b.WorldBossSchedule(), {}, [])
check("wb_check at 22:24 does not run the World Boss trip", calls == [])
at(F, 22, 10); b.wb_check(b.WorldBossSchedule(), {}, [])
check("wb_check at 22:10 (10 min after the boss time) still runs it", calls == [1])
check("the times come from BOT_BOSS_TIMES (the window), not from a fixed value", "22:00" not in open(new, encoding="utf-8").read().split("BOSS_LATE_MIN")[1][:2000].replace('BOSS_TIMES_DEFAULT = "14:00,22:00"', ""))
print(f"\n{sum(R)}/{len(R)} checks passed", flush=True)
