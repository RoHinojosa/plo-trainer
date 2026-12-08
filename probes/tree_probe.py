import sys
sys.setrecursionlimit(10000)
NAMES=["UTG","MP","HJ","CO","BTN","SB","BB"]
RESET=True
NORAISE_WHEN_CAPPED=False
CALLERS_ONLY_BEFORE_ACTED=False
def count(stack, limps="none", cap_limps=True, blinds_exempt=False, sb_complete=True, cap=2, thr=0.6):
    n=7
    inv=[0]*n; inv[5]=0.5; inv[6]=1.0
    res={"nodes":0,"edges":0,"term":0}
    def rec(inv, folded, allin, acted, cb, callers, raised, pos):
        # find next actor
        for k in range(n):
            i=(pos+k)%n
            if folded[i] or allin[i]: continue
            # needs to act if not acted or inv<cb
            if (not acted[i]) or inv[i]<cb:
                break
        else:
            res["term"]+=1; return
        live=[j for j in range(n) if not folded[j]]
        if len(live)==1: res["term"]+=1; return
        # if only one non-allin player and he's matched, done
        pot=sum(inv); c=cb-inv[i]
        acts=[]
        facing_blind_only = (not raised)  # no raise yet: facing BB or limps
        can_call = True
        if c>0 or True:
            pass
        if not raised:
            # unopened: call = limp (or BB check)
            if i==6: acts.append("check")
            elif limps=="none": pass
            else:
                capped = cap_limps and callers>=cap and not (blinds_exempt and i in (5,6))
                if i==5 and not sb_complete: pass
                elif not capped: acts.append("limp")
        else:
            capped = callers>=cap
            if not capped or c>=stack-inv[i]: acts.append("call")
        if c>0 or (not raised and i!=6): acts.append("fold") if (c>0) else None
        # raise
        capd = raised and callers>=cap
        if cb<stack and stack-inv[i]>c and not (NORAISE_WHEN_CAPPED and capd):
            to=cb+pot+c
            if to>=thr*stack-1e-9 or to>=stack: to=stack
            acts.append(("raise",to))
        if c>0 and "fold" not in acts: acts.append("fold")
        res["nodes"]+=1; res["edges"]+=len(acts)
        for a in acts:
            inv2=inv[:];f2=folded[:];al2=allin[:];ac2=acted[:]
            ac2[i]=True
            if a=="fold": f2[i]=True; rec(inv2,f2,al2,ac2,cb,callers,raised,(i+1)%n)
            elif a in("call","limp","check"):
                inv2[i]=min(cb,stack)
                if inv2[i]>=stack: al2[i]=True
                rec(inv2,f2,al2,ac2,cb,callers+(0 if a=="check" else 1),raised,(i+1)%n)
            else:
                to=a[1]; inv2[i]=to
                if to>=stack: al2[i]=True
                ac2=[False]*n; ac2[i]=True
                rec(inv2,f2,al2,ac2,to,(0 if RESET else callers),True,(i+1)%n)
    rec(inv,[False]*n,[False]*n,[False]*n,1.0,0,False,0)
    return res
if __name__=="__main__":
    for s in (30,100):
        print(s,"no limps",count(s))
