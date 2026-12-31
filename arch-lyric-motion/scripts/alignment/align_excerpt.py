#!/usr/bin/env python3
"""Review-only local song excerpt detection. Never marks timings approved."""
import argparse,sys
from pathlib import Path
import numpy as np
from align import (SR,local_file,decode_audio,pitch_variant,read_json,write_json,export,
                   validate_words,graphemes,clean_text,encode_words,parse_vocab,ctc_align,token_words,emissions,ort_session)
from clip_match import infer_excerpt

def collect(stem,model,language,threads,factors):
    from faster_whisper import WhisperModel
    m=WhisperModel(str(model),device="cpu",compute_type="int8",local_files_only=True,cpu_threads=threads)
    for factor in factors:
        a,f=(stem,1.) if factor==1. else pitch_variant(stem,factor)
        segs,_=m.transcribe(a.astype(np.float32),language=language,initial_prompt=None,temperature=0,
                     beam_size=5,condition_on_previous_text=False,word_timestamps=True,vad_filter=False,no_speech_threshold=.6)
        out=[]
        for s in segs:
            out.append({"text":s.text.strip(),"start":float(s.start*f),"end":float(s.end*f),"no_speech":float(s.no_speech_prob),
                        "words":[{"text":w.word,"start":float(w.start*f),"end":float(w.end*f),"probability":float(w.probability)} for w in s.words or []]})
        yield {"name":model.name+"/"+str(factor),"segments":out}

def asr_cues(row):
    # Only observed span timings. If exact words and ASR tokenization differ,
    # allow a visible draft allocation within that observed span; never claim
    # phonetic timing or mark final ready, and identify these groups in report.
    result=[]
    for g in row["groups"]:
        ts=row["tokens"][g["target_start"]:g["target_end"]]
        n=[len(graphemes(t)) for t in ts];start,end=g["start"],g["end"]
        if end<=start:return []
        boundaries=np.r_[0.,np.cumsum(n)/sum(n)]*(end-start)+start
        for i,t in enumerate(ts):
            result.append({"text":t,"start":float(boundaries[i]),"end":float(boundaries[i+1]),
                           "confidence":float(g["similarity"]),"timingBasis":"asr_observed_word" if len(ts)==1 else "asr_group_approximation"})
    return result

def run(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config",required=True);p.add_argument("--out",required=True)
    p.add_argument("--stem");p.add_argument("--asr-model",action="append",default=[])
    p.add_argument("--asr-evidence",action="append",default=[],help="local unprompted observed view arrays; review only")
    p.add_argument("--factors",default="1,.85")
    p.add_argument("--model");p.add_argument("--vocab");p.add_argument("--threads",type=int,default=2)
    a=p.parse_args(argv);cp=local_file(a.config);cfg=read_json(cp)
    cfg["audio"]=str(local_file(cfg["audio"],cp.parent));audio=decode_audio(cfg["audio"]);duration=len(audio)/SR
    stem=decode_audio(local_file(a.stem)) if a.stem else audio
    if abs(len(stem)-len(audio))>560:raise ValueError("Stem is not aligned to uploaded recording")
    stem=np.pad(stem,(0,max(0,len(audio)-len(stem))))[:len(audio)]
    o=Path(a.out);o.mkdir(parents=True,exist_ok=True);views=[]
    for f in a.asr_evidence:views+=read_json(local_file(f))
    for model in a.asr_model:
        for v in collect(stem,local_file(model,directory=True),cfg.get("language"),max(1,a.threads),[float(x) for x in a.factors.split(",")]):
            views.append(v);write_json(o/"asr_views.json",views)
    if not views:raise ValueError("local unprompted ASR evidence required")
    match=infer_excerpt(cfg["lyrics"],views,duration);write_json(o/"excerpt_evidence.json",match)
    rows=match["rows"];passes=[]
    if a.model and a.vocab:
        voc,blank=parse_vocab(local_file(a.vocab),None);m=ort_session(local_file(a.model),max(1,a.threads))
        for name,s,f in (("stem",stem,1.),("pitch",*pitch_variant(stem,.85))):
            ll,t=emissions(s,m);passes.append((name,ll,t*f))
    accepted=[];words=[];details=[]
    for i,r in enumerate(rows):
        exact=sum(any(clean_text(t)==clean_text(a["text"]) for a in r["obs"]) for t in r["tokens"])
        # Diagnostic mode may expose less-certain *actual observed* text
        # matches for listener review. Never treat this as verified timing.
        if len(r["peers"])<2 and r["similarity"]<.78:
            if not r.get("contextEvidence") and not (r["similarity"]>=.64 and exact>=3):continue
        w=asr_cues(r);basis="ASR observed spans, not phonetic"
        # Optional bounded CTC. Never extend into an unsupported lyric row.
        if passes:
            enc=encode_words(r["tokens"],voc,blank);paths=[];names=[]
            for nm,ll,t in passes:
                sel=(t>=r["start"]+.012)&(t<=r["end"]-.012)
                try:path,_=ctc_align(ll[sel],t[sel],enc[0],blank);paths.append(path);names.append(nm)
                except ValueError:pass
            if paths:
                try:
                    candidate,meta=token_words(enc,paths,duration,cfg.get("language",""),None,names)
                    validate_words(candidate,r["tokens"],duration)
                    # Weak CTC paths often drift many hundreds of ms. Use
                    # acoustic anchors only when better than the ASR hypothesis.
                    if np.median([x["confidence"] for x in candidate])>=.30 and max(x["max_pass_spread"] for x in meta)<.45:
                        w=candidate;basis="CTC bounded by unprompted ASR row"
                except ValueError:pass
        if not w:continue
        if words and w[0]["start"]<words[-1]["end"]-.00001:continue
        try:validate_words(w,r["tokens"],duration)
        except ValueError:continue
        accepted.append(r["text"]);words.extend(w);details.append({**r,"timingBasis":basis})
    if not accepted:print("Review required: no structurally valid supported row");return 2
    validate_words(words," ".join(accepted).split(),duration)
    report={"status":"review_required","method":"unprompted local ASR excerpt match + optional local CTC",
        "source":"user-provided audio/text only","duration":duration,
        "diagnosticPreviewAllowed":len(words)>=8 and bool(details),
        "warnings":["Observed ASR timings and approximate glyph reveals are NOT verified pronunciation anchors.",
                    "Only supported excerpt rows retained; gaps/omitted backing vocals require review.",
                    "Manual listening/confirmed cues required for final; diagnostic preview never eligible."],
        "selected_view":match["best_view"],"details":details}
    render_cfg={**cfg,"lyrics":accepted};write_json(o/"excerpt-config.json",render_cfg)
    export(o,render_cfg,accepted,words,report)
    print(f"Review required: {len(accepted)} rows / {len(words)} words, last observed span {words[-1]['end']:.3f}s")
    return 2
if __name__=="__main__":
    try:sys.exit(run())
    except (ValueError,ImportError,FileNotFoundError,KeyError) as e:print("ALIGN EXCERPT FAILED:",e,file=sys.stderr);sys.exit(1)
