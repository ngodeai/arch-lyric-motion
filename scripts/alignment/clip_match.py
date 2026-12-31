"""Independent ASR excerpt hypotheses; never authorizes a final render."""
import difflib,math,re
from align import clean_text,agreement

def variants(rows):
    seen=set()
    for i,row in enumerate(rows):
        row=" ".join(row.split());lead=" ".join(re.sub(r"\([^)]*\)"," ",row).split())
        for text,form in [(row,"full"),(lead,"lead-only")]:
            if not text or (text,form) in seen or (form=="lead-only" and text==row):continue
            seen.add((text,form));t=text.split()
            yield i,t,form
            for n in range(4,len(t)):
                yield i,t[:n],form+":prefix"
                yield i,t[-n:],form+":suffix"

def similarity(a,b):
    a,b=clean_text(a),clean_text(b)
    return difflib.SequenceMatcher(None,a,b,autojunk=False).ratio() if a and b else 0.

def observed(view,duration):
    w=[]
    for s in view.get("segments",[]):
        if s.get("no_speech",s.get("no_speech_probability",0.))>.8:continue
        for a in s.get("words",[]):
            start,end=a.get("start"),a.get("end")
            if not isinstance(start,(int,float)) or not isinstance(end,(int,float)) or not math.isfinite(start) or not math.isfinite(end):continue
            if end-start<.018 or start<-.02 or end>duration+.1 or not clean_text(a.get("text","")):continue
            if w and start<w[-1]["end"]-.025:continue
            w.append({**a,"start":max(0.,start),"end":min(duration,end)})
    return w

def alignment(tokens,obs):
    """Map contiguous observed spans to one-or-more target words honestly.
    A multi-target grouping is a shared uncertain span, not verified word timing."""
    n,m=len(tokens),len(obs);dp=[[-1e9]*(m+1) for _ in range(n+1)]
    bt={};dp[0][0]=0.
    for i in range(n):
        for j in range(m):
            if dp[i][j]<-1e8:continue
            for a,b in ((1,1),(1,2),(2,1),(1,3),(3,1)):
                if i+a>n or j+b>m:continue
                s=similarity(" ".join(tokens[i:i+a])," ".join(w["text"] for w in obs[j:j+b]))
                v=dp[i][j]+s*(a+b)-.55*(a+b-2)+(1.6 if a==b==1 and s>.98 else 0.)
                if v>dp[i+a][j+b]:
                    dp[i+a][j+b]=v;bt[(i+a,j+b)]=(i,j,s)
    if (n,m) not in bt:return []
    p=[];i,j=n,m
    while i or j:
        a,b,s=bt[(i,j)]
        p.append({"target_start":a,"target_end":i,"observed_start":b,"observed_end":j,
                  "similarity":s,"start":obs[b]["start"],"end":obs[j-1]["end"]})
        i,j=a,b
    return list(reversed(p))

def match_view(rows,view,duration):
    obs=observed(view,duration);n=len(obs);cs={};vs=list(variants(rows))
    for i in range(n):
        for row,t,form in vs:
            k=len(t)
            if k<3:continue
            for end in range(i+max(3,k-2),min(n,i+k+3)+1):
                w=obs[i:end];st,en=w[0]["start"],w[-1]["end"]
                if en-st<.28 or en-st>max(4.5,.9*k):continue
                if ":suffix" in form and st>1.6:continue
                if ":prefix" in form and en<duration-1.6:continue
                tx=" ".join(t);asr=" ".join(a["text"] for a in w);sim=similarity(tx,asr)
                if sim<.60:continue
                groups=alignment(t,w)
                if not groups:continue
                good=sum(g["target_end"]-g["target_start"] for g in groups if g["similarity"]>=.68)
                exact=sum(g["similarity"]>.999 for g in groups)
                if good<max(2,math.ceil(k*.42)) or exact<1:continue
                score=k*(sim-.23)+.35*good+.15*exact-(.5 if ":" in form else 0.)
                c={"row":row,"tokens":t,"text":tx,"form":form,"obs":w,"observed":asr,"i":i,"j":end,
                   "start":st,"end":en,"similarity":sim,"groups":groups,"score":score}
                key=(i,end,tx)
                if key not in cs or cs[key]["score"]<score:cs[key]=c
    cs=sorted(cs.values(),key=lambda c:(c["j"],c["i"]))
    dp=[];back=[]
    for i,c in enumerate(cs):
        val=c["score"];idx=-1
        for j,p in enumerate(cs[:i]):
            if p["j"]>c["i"] or p["end"]>c["start"]+.015:continue
            q=dp[j]+c["score"]+(.25 if c["row"]==p["row"]+1 else 0.)
            if q>val:val=q;idx=j
        dp.append(val);back.append(idx)
    if not dp:return {"name":view.get("name","unknown"),"rows":[],"score":0.}
    i=max(range(len(dp)),key=dp.__getitem__);v=dp[i];chain=[]
    while i>=0:chain.append(cs[i]);i=back[i]
    return {"name":view.get("name","unknown"),"rows":list(reversed(chain)),"score":v}

def infer_excerpt(rows,views,duration):
    cs=[match_view(rows,v,duration) for v in views]
    if not cs:return {"status":"review_required","rows":[]}
    best=max(cs,key=lambda c:c["score"]);result=[]
    # A remix may obscure one line between two well-supported neighboring
    # phrases. Insert ONLY an exact source line with a distinct observed gap
    # containing lexical evidence, and mark it context-dependent. This is not
    # a certification, nor a way to complete unsupported tails.
    src=[" ".join(re.sub(r"\([^)]*\)"," ",x).split()) for x in rows]
    v=next(v for v in views if v.get("name","unknown")==best["name"])
    obs=observed(v,duration);chain=best["rows"];aug=[]
    for i,r in enumerate(chain):
        aug.append(r)
        if i+1>=len(chain):continue
        q=chain[i+1]
        expected={src[k+1] for k in range(len(src)-2) if src[k]==r["text"] and src[k+2]==q["text"]}
        if len(expected)!=1 or q["i"]<=r["j"]:continue
        text=next(iter(expected));t=text.split();w=obs[r["j"]:q["i"]]
        if len(w)<3 or len(t)<3 or w[-1]["end"]-w[0]["start"]>5.:continue
        asr=" ".join(x["text"] for x in w);g=alignment(t,w)
        score=similarity(text,asr)
        exact_inform={clean_text(x) for x in t if len(clean_text(x))>=5 and any(clean_text(x)==clean_text(a["text"]) for a in w)}
        near=[x for x in g if x["similarity"]>=.56]
        if not g or score<.40 or not exact_inform or not near:continue
        aug.append({"row":-1,"tokens":t,"text":text,"form":"context-gap","obs":w,"observed":asr,
                    "i":r["j"],"j":q["i"],"start":w[0]["start"],"end":w[-1]["end"],
                    "similarity":score,"groups":g,"score":0.,
                    "contextEvidence":{"before":r["text"],"after":q["text"],"exact_anchor_count":len(exact_inform)}})
    for r in aug:
        peers=[]
        for c in cs:
            for q in c["rows"]:
                intersect=max(0.,min(r["end"],q["end"])-max(r["start"],q["start"]))
                if similarity(r["text"],q["text"])>.9 and intersect>.5*min(r["end"]-r["start"],q["end"]-q["start"]):
                    peers.append({"view":c["name"],"similarity":q["similarity"],"start":q["start"],"end":q["end"]});break
        result.append({**r,"peers":peers})
    return {"status":"review_required","best_view":best["name"],"rows":result,"candidate_views":cs}
