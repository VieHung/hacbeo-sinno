# Envelope density of a PERFECT player, replaying index.html's stepRun/spawnRow: takes every envelope and every fly
# power-up, dodges slow ones, never crashes. Backs the cap in supabase/schema.sql (lb_max_env). Usage: python3 tools/envsim.py
import random, statistics
SPAWNZ=-105
def run(secs, dt=1/60):
    t=speed=0; speed=11; dist=0; nxt=24; flyT=0; slowT=0; env=0; pend=[]  # pend: (z_remaining, kind, n)
    while t<secs:
        v=speed*(.55 if slowT>0 else 1); t+=dt; speed=min(27,speed+dt*.16); dist+=v*dt*.5; nxt-=v*dt
        flyT=max(0,flyT-dt); slowT=max(0,slowT-dt)
        for p in pend: p[0]-=v*dt
        for p in [p for p in pend if p[0]<=0]:
            pend.remove(p)
            if p[1]=='env': env+=p[2]
            elif p[1]=='fly': flyT=6
        if nxt<=0:
            z=SPAWNZ; eta=-z/max(1,speed*(.55 if slowT>0 else 1))
            if flyT-eta>.8: pend.append([-z,'env',6])
            else:
                r=random.random(); n=4 if r<.42 else 3 if r<.56 else 0 if r<.78 else 6
                if n: pend.append([-z,'env',n])
                if random.random()<.08 and flyT<=0 and slowT<=0 and random.random()<.55: pend.append([-z+6,'fly',0])
            nxt=max(16,27-speed*.45)
    return env,dist
for secs in (300,3000):
    xs=[run(secs) for _ in range(20 if secs==300 else 6)]
    d=[100*e/dd for e,dd in xs]
    print(f"{secs:>5}s perfect player: dist≈{statistics.mean(x[1] for x in xs):.0f} m, env/100m mean {statistics.mean(d):.1f}, max {max(d):.1f}")
