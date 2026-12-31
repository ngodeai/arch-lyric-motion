#!/usr/bin/env python3
"""Offline user-provided lyrics/audio -> verified-candidate Arch lyric cues.

No retrieval, downloads, cloud requests, or song-specific heuristics. A CTC
alignment is an acoustic hypothesis, never proof that the transcript is sung.
"""
import argparse
import collections
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import unicodedata
import wave

# Force explicitly local Hugging Face and ASR assets. No external audio/API calls.
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
import numpy as np

SR = 16000


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path, obj):
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def local_file(path, base=Path.cwd(), directory=False):
    if not isinstance(path, (Path, str)) or not str(path):
        raise ValueError("a local file path is required")
    if "://" in str(path):
        raise ValueError("remote URLs are not accepted")
    p = (base / Path(path)).expanduser().resolve()
    if not (p.is_dir() if directory else p.is_file()):
        raise FileNotFoundError(str(p))
    return p


def decode_audio(path, sr=SR, channels=1):
    p = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-map", "0:a:0",
                        "-vn", "-ar", str(sr), "-ac", str(channels), "-f", "f32le", "pipe:1"],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    a = np.frombuffer(p.stdout, dtype="<f4").copy()
    if len(a) % channels or len(a) < sr // 10 * channels or not np.isfinite(a).all():
        raise ValueError("audio is empty, invalid, or shorter than 100 ms")
    return a if channels == 1 else a.reshape(-1, channels).T


def graphemes(s):
    try:
        import regex
        return regex.findall(r"\X", s)
    except ImportError:
        # Exact standard Latin + combining marks; require regex for complex graphemes.
        if any(c == "\u200d" or ord(c) >= 0x1f000 for c in s):
            raise ValueError("Install regex to handle complex Unicode graphemes.")
        ans = []
        for c in s:
            if ans and unicodedata.combining(c):
                ans[-1] += c
            else:
                ans.append(c)
        return ans


def lyrics_tokens(rows):
    if not isinstance(rows, list) or not rows or not all(isinstance(r, str) and r.strip() for r in rows):
        raise ValueError("config.lyrics must be nonempty rows of exact user-supplied lyrics")
    return [(i, w) for i, r in enumerate(rows) for w in r.split()]


def parse_vocab(path, blank):
    raw = read_json(path)
    if isinstance(raw, list):
        raw = {v:i for i,v in enumerate(raw)}
    if not isinstance(raw, dict) or not raw or not all(isinstance(k,str) and isinstance(v,int) and v>=0 for k,v in raw.items()):
        raise ValueError("vocab must be token->integer ID JSON (or a token list)")
    if len(set(raw.values())) != len(raw):
        raise ValueError("duplicate IDs in vocabulary")
    if blank is None:
        blank = next((raw[k] for k in ("[PAD]", "<blank>", "<pad>", "[BLANK]") if k in raw), None)
    if blank is None or blank not in raw.values():
        raise ValueError("blank ID unknown; pass --blank-id")
    return raw, blank


def normalized(g):
    return "".join(x for x in unicodedata.normalize("NFKD", g.casefold()) if not unicodedata.combining(x))


def vocab_id(vocab,token):
    if token in vocab:return vocab[token]
    ids={v for k,v in vocab.items() if len(k)==1 and normalized(k)==token}
    return next(iter(ids)) if len(ids)==1 else None


def encode_words(words, vocab, blank, separator="auto"):
    sep = "|" if separator == "auto" and "|" in vocab else None if separator in ("auto", "none") else separator
    if sep is not None and sep not in vocab:
        raise ValueError("word separator not in vocab")
    ids, refs, original = [], [], []
    for wi, word in enumerate(words):
        gs = graphemes(word)
        mapping = []
        for gi, g in enumerate(gs):
            # Keep punctuation in displayed text; no false phonetic token is assigned.
            apostrophe=g in ("'","’") and 0<gi<len(gs)-1 and gs[gi-1].isalpha() and gs[gi+1].isalpha() and vocab_id(vocab,"'") is not None
            if not apostrophe and all(unicodedata.category(c).startswith(("P", "Z")) for c in g):
                mapping.append([])
                continue
            n = "'" if apostrophe else normalized(g)
            scheme = [n] if vocab_id(vocab,n) is not None else list(n)
            if not scheme or any(vocab_id(vocab,c) in (None,blank) for c in scheme):
                raise ValueError(f"Unsupported acoustic grapheme {g!r} in {word!r}; use matching local model/vocab or reviewed manual cues.")
            tok = []
            for c in scheme:
                tok.append(len(ids))
                ids.append(vocab_id(vocab,c))
                refs.append((wi, gi, c))
            mapping.append(tok)
        if not any(mapping):
            raise ValueError(f"Cannot align punctuation-only word {word!r}; use manual reviewed cues.")
        original.append((gs,mapping))
        if sep is not None and wi != len(words)-1:
            ids.append(vocab[sep]); refs.append(None)
    return np.asarray(ids,dtype=np.int64),refs,original,sep


def ort_session(model, threads):
    import onnxruntime as ort
    opt=ort.SessionOptions(); opt.intra_op_num_threads=threads; opt.inter_op_num_threads=1
    opt.graph_optimization_level=ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
    return ort.InferenceSession(str(model),sess_options=opt,providers=["CPUExecutionProvider"])


def logsoftmax(x):
    x = np.asarray(x, np.float32)
    z = x.max(-1,keepdims=True); y=x-z
    return (y - np.log(np.exp(y).sum(-1,keepdims=True))).astype(np.float32)


def emissions(audio, sess, stride=320, frame_center=200, core=6, context=1, input_normalize=True):
    """For convolutional 16k CTC such as wav2vec2; aligned overlapping chunks."""
    y=np.asarray(audio,np.float32)
    if input_normalize:
        y=(y-y.mean())/(y.std()+1e-8)
    if not y.std()>1e-5:
        raise ValueError("source contains silence or no usable signal")
    c=max(stride,int(core*SR/stride)*stride);o=max(0,int(context*SR/stride)*stride)
    inp=sess.get_inputs()
    if len(inp) not in (1,2):
        raise ValueError("Unsupported ONNX inputs; expected wav2vec2 waveform and optional attention mask")
    result=[];times=[]
    for s in range(0,len(y),c):
        a=max(0,s-o);b=min(len(y),s+c+o)
        seg=y[a:b]
        if len(seg)<800:seg=np.pad(seg,(0,800-len(seg)))
        data={inp[0].name:seg[None].astype(np.float32)}
        if len(inp)==2:
            if "mask" not in inp[1].name.lower():
                raise ValueError("Second ONNX input is not an attention mask")
            data[inp[1].name]=np.ones((1,len(seg)),np.int64)
        out=np.asarray(sess.run(None,data)[0])
        if out.ndim==3 and out.shape[0]==1:out=out[0]
        if out.ndim!=2 or out.shape[0]==0 or not np.isfinite(out).all():
            raise ValueError("ONNX output is not [batch,frames,vocabulary] CTC emissions")
        ts=(a+np.arange(len(out))*stride+frame_center)/SR
        sel=(ts>=s/SR)&(ts<min(s+c,len(y))/SR)
        result.append(logsoftmax(out[sel]));times.extend(ts[sel].tolist())
    t=np.asarray(times);ll=np.concatenate(result)
    if not len(t) or (np.diff(t)<=0).any():
        raise ValueError("CTC model stride/frame origin mismatch")
    return ll,t


def ctc_align(ll, t, labels, blank):
    """Monotonic Viterbi path; returns per-token acoustic spans, scores and peaks."""
    ll=np.asarray(ll,np.float32);t=np.asarray(t,float)
    if ll.ndim!=2 or len(t)!=len(ll) or len(t)<2 or (np.diff(t)<=0).any():
        raise ValueError("invalid emissions/time grid")
    if not np.isfinite(ll).all() or labels.max(initial=0)>=ll.shape[1] or blank>=ll.shape[1]:
        raise ValueError("invalid CTC logits or mismatched vocabulary")
    needed=len(labels)+int(np.count_nonzero(labels[1:]==labels[:-1]))
    if needed>len(t):
        raise ValueError("Audio too short for exact lyric token sequence; trim supplied text or use manual timing.")
    # Prevent extremely large accidental allocations on full albums.
    ns=2*len(labels)+1;nt=len(t)
    if ns*nt>140_000_000:
        raise ValueError("Clip/text too long for in-memory CTC; split into approved lyric sections")
    st=np.full(ns,blank,dtype=np.int64);st[1::2]=labels
    neg=np.float32(-1e20)
    scores=np.full(ns,neg,dtype=np.float32);scores[0]=0.
    skip=np.zeros(ns,bool);skip[2:]=(st[2:]!=blank)&(st[2:]!=st[:-2])
    bt=np.zeros((nt,ns),np.uint8)
    for k,row in enumerate(ll):
        a=scores;b=np.r_[neg,scores[:-1]];c=np.where(skip,np.r_[neg,neg,scores[:-2]],neg)
        best=np.maximum(np.maximum(a,b),c)
        bt[k]=np.where(a>=best,0,np.where(b>=c,1,2))
        scores=best+row[st]
    state=ns-1 if scores[-1]>=scores[-2] else ns-2
    path_score=float(scores[state]/nt)
    if not math.isfinite(path_score) or path_score<-1e10:
        raise ValueError("No valid CTC alignment path")
    states=np.empty(nt,dtype=np.int64)
    for k in range(nt-1,-1,-1):
        states[k]=state
        state-=int(bt[k,state])
    if state!=0:
        raise ValueError("Incomplete CTC path")
    hop=float(np.median(np.diff(t)));out=[]
    for j,label in enumerate(labels):
        frames=np.where(states==2*j+1)[0]
        if not len(frames):raise ValueError("alignment skipped a supplied token")
        peak=int(frames[np.argmax(ll[frames,label])])
        out.append({"start":max(0.,float(t[frames[0]]-hop/2)),
                    "end":float(t[frames[-1]]+hop/2),
                    "peak":float(t[peak]),
                    "posterior":float(np.exp(ll[peak,label])),
                    "greedy":bool(np.argmax(ll[peak])==label)})
    return out,path_score


def greedy_text(ll, vocab, blank, sep):
    reverse={v:k for k,v in vocab.items()};ix=ll.argmax(-1)
    seq=[reverse.get(int(c),"") for i,c in enumerate(ix) if c!=blank and (i==0 or c!=ix[i-1])]
    return "".join(seq).replace(sep or "\0"," ")


def levenshtein(a,b):
    row=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        nxt=[i]
        for j,y in enumerate(b,1):nxt.append(min(row[j]+1,nxt[-1]+1,row[j-1]+(x!=y)))
        row=nxt
    return row[-1]


def clean_text(s):
    return "".join(c for c in normalized(s) if c.isalnum())


def agreement(a,b):
    x=clean_text(a);y=clean_text(b)
    return max(0.,1.-levenshtein(x,y)/max(1,len(x),len(y)))


def asr_passes(audio, model_path, language, text, threads):
    from faster_whisper import WhisperModel
    model=WhisperModel(str(model_path),device="cpu",compute_type="int8",cpu_threads=threads,local_files_only=True)
    out={}
    for guided in (False,True):
        it,info=model.transcribe(audio.astype(np.float32),language=language or None,
                initial_prompt=text if guided else None,temperature=0,beam_size=5,
                condition_on_previous_text=False,word_timestamps=True,
                vad_filter=False,no_speech_threshold=.6)
        segments=[];transcript=[]
        for s in it:
            transcript.append(s.text.strip())
            segments.append({"start":float(s.start),"end":float(s.end),"text":s.text,
                  "avg_logprob":float(s.avg_logprob),"no_speech_prob":float(s.no_speech_prob),
                  "words":[{"text":w.word,"start":float(w.start),"end":float(w.end),"probability":float(w.probability)}
                           for w in (s.words or [])]})
        tx=" ".join(transcript)
        out["guided" if guided else "unprompted"]={"text":tx,"agreement":agreement(text,tx),
                    "detected_language":info.language,"segments":segments}
    return out


def separate_mdx(audio_path, model_path, threads):
    """Optional MDX 4-channel spectrogram -> vocal estimate (Kim_Vocal_2 shape).
    Model supplied locally. Other separator models require external precomputed --stem.
    """
    from scipy.signal import resample_poly
    n=7680;hop=1024;F=3072;T=256;ctx=32;block=T-2*ctx
    x=decode_audio(audio_path,44100,2);window=np.hanning(n+1)[:-1].astype(np.float32)
    sess=ort_session(model_path,threads);inp=sess.get_inputs()[0]
    if list(inp.shape)[-3:]!=[4,F,T]:
        raise ValueError("Unsupported MDX model shape; use a pre-separated local --stem.")
    # Chunk waveform and STFT input rather than materializing all STFT frames.
    xp=np.pad(x,((0,0),(n//2,n//2+hop)),mode="reflect")
    count=(xp.shape[-1]-n)//hop+1
    y=np.zeros((2,hop*(count-1)+n),np.float32);den=np.zeros(y.shape[-1],np.float32)
    all_frames=np.lib.stride_tricks.sliding_window_view(xp,n,axis=1)[:,::hop,:]
    for s in range(0,count,block):
        a=s-ctx;frames=all_frames[:,max(0,a):min(count,a+T),:]
        spec=np.fft.rfft(frames*window,axis=-1).transpose(0,2,1)
        zz=np.stack((spec[0,:F].real,spec[0,:F].imag,spec[1,:F].real,spec[1,:F].imag)).astype(np.float32)
        lef=max(0,-a);rig=T-lef-zz.shape[-1]
        zz=np.pad(zz,((0,0),(0,0),(lef,rig)));zz[:,:3]=0.
        pred=np.asarray(sess.run(None,{inp.name:zz[None]})[0][0])
        valid=min(block,count-s);pred=pred[:,:,ctx:ctx+valid]
        if pred.shape!=(4,F,valid):raise ValueError("MDX output shape mismatch")
        spec=np.zeros((2,n//2+1,valid),np.complex64)
        spec[0,:F]=pred[0]+1j*pred[1];spec[1,:F]=pred[2]+1j*pred[3]
        samples=np.fft.irfft(spec.transpose(0,2,1),n=n,axis=-1).astype(np.float32)
        for j in range(valid):
            off=(s+j)*hop;y[:,off:off+n]+=samples[:,j]*window;den[off:off+n]+=window*window
    y=(y/(den[None]+1e-7))[:,n//2:n//2+x.shape[-1]]
    return resample_poly(y.mean(0),160,441).astype(np.float32)


def pitch_variant(audio, factor):
    # Resample with duration change preserving index relationship: t_original = factor*t_variant.
    from scipy.signal import resample_poly
    from fractions import Fraction
    ratio=Fraction(1/factor).limit_denominator(1000)
    return resample_poly(audio,ratio.numerator,ratio.denominator).astype(np.float32), ratio.denominator/ratio.numerator


def syllable_ranges(gs, language):
    """Deterministic Indonesian orthographic grouping; not a universal syllabifier."""
    if (language or "").lower().split("-")[0]!="id" or len(gs)<2:
        return [(0,len(gs))]
    lower=[normalized(g) for g in gs];units=[];i=0
    while i<len(gs):
        a=lower[i];b=lower[i+1] if i+1<len(gs) else ""
        if a+b in ("ng","ny","sy","kh"):
            units.append((i,i+2,a+b,False));i+=2
        elif a+b in ("ai","au","oi","ei") and (i+2==len(gs) or all(unicodedata.category(c).startswith("P") for c in "".join(gs[i+2:]))):
            units.append((i,i+2,a+b,True));i+=2
        else:
            units.append((i,i+1,a,a in "aiueo" and bool(a)));i+=1
    nuclei=[i for i,u in enumerate(units) if u[3]]
    if len(nuclei)<2:return [(0,len(gs))]
    cuts=[0]
    for left,right in zip(nuclei,nuclei[1:]):
        # A single intervocalic consonant starts the next syllable; longer cluster
        # splits before its final onset unit. Digraphs are kept intact.
        k=right if right==left+1 else right-1
        cuts.append(units[k][0])
    cuts.append(len(gs))
    return [(a,b) for a,b in zip(cuts,cuts[1:]) if a<b]


def sustain_to(audio, end, limit):
    """Visual sustain only, estimated from contiguous separated-vocal energy.
    Does not infer letter onsets or stretch into a silence."""
    end=float(end);limit=min(float(limit),end+1.5)
    if limit<=end+.04:return end
    a=max(0,int((end-.16)*SR));b=min(len(audio),int((end+.12)*SR))
    peak=float(np.sqrt(np.mean(audio[a:b]**2))+1e-8) if b>a else 0.
    if peak<1e-5:return end
    hop=int(.02*SR);threshold=max(.10*peak, 1e-5)
    last=end;quiet=0
    for i in range(int(end*SR),min(len(audio)-hop,int(limit*SR)),hop):
        level=float(np.sqrt(np.mean(audio[i:i+hop]**2)))
        if level>=threshold:last=(i+hop)/SR;quiet=0
        else:
            quiet+=1
            if quiet>=5:break
    return max(end,min(last,limit))


def token_words(encoded, paths, duration, language, stem, pass_names):
    ids,refs,original,sep=encoded
    # Same path weights for ALL tokens preserve disjoint spans; per-token
    # path switching followed by monotonic clipping destroyed words.
    ids,refs,original,sep=encoded
    q=np.array([np.mean([a["posterior"]*(1.15 if a["greedy"] else .85) for a in p]) for p in paths])
    weights=np.maximum(.01,q)**2;weights/=weights.sum()
    cons=[]
    for j in range(len(ids)):
        ps=[p[j] for p in paths]
        v=np.array([p["start"] for p in ps]);ends=np.array([p["end"] for p in ps])
        a=max(0.,min(duration,float(np.dot(v,weights))));b=max(0.,min(duration,float(np.dot(ends,weights))))
        if cons:a=max(a,cons[-1]["end"])
        if b<=a:raise ValueError("Zero-duration acoustic token; verify excerpt/timing rather than inventing a span")
        spread=float(np.ptp(v));conf=float(np.dot([p["posterior"] for p in ps],weights)*np.exp(-min(spread,2.)*.65))
        cons.append({"start":a,"end":b,"confidence":conf,"spread":spread,
                     "passes":{nm:{"start":p["start"],"end":p["end"],"posterior":p["posterior"],"greedy":p["greedy"]} for nm,p in zip(pass_names,ps)}})
    words=[];details=[]
    for wi,(gs,mapping) in enumerate(original):
        obj=[];gout=[];letterq=[]
        for gi,toks in enumerate(mapping):
            if toks:
                c=[cons[i] for i in toks];obj.extend(c)
                gout.append(c[0]["start"]);letterq.append({"grapheme":gs[gi],"acoustic":True,"start":c[0]["start"],
                        "end":c[-1]["end"],"confidence":float(np.mean([q["confidence"] for q in c])),"tokens":c})
            else:
                gout.append(None);letterq.append({"grapheme":gs[gi],"acoustic":False,"confidence":None})
        first=obj[0]["start"];raw_end=max(obj[-1]["end"],first)
        for gi,g in enumerate(gout):
            if g is None:
                # Silent punctuation is attached to the nearest adjacent reveal.
                value=next((t for t in gout[gi+1:] if t is not None),raw_end)
                if gi and not any(t is not None for t in gout[gi+1:]):value=max(value,gout[gi-1])
                gout[gi]=value
        gout=np.maximum.accumulate(gout).tolist()
        if len(words) and first<words[-1]["start"]:raise ValueError("nonmonotonic token consensus")
        conf=float(np.mean([q["confidence"] for q in obj]));word="".join(gs)
        words.append({"text":word,"start":first,"end":max(raw_end,gout[-1]),
                      "glyphOnsets":gout,"confidence":conf})
        details.append({"text":word,"confidence":conf,"max_pass_spread":max(q["spread"] for q in obj),
                        "low_confidence_glyph_count":sum(q["confidence"]<.25 for q in obj),"glyphs":letterq})
    for i,w in enumerate(words):
        next_on=words[i+1]["start"] if i+1<len(words) else duration
        w["end"]=min(duration,max(w["start"],w["glyphOnsets"][-1],min(w["end"],next_on)))
        if stem is not None:w["end"]=sustain_to(stem,w["end"],next_on)
        if w["end"]>next_on+.001:
            raise ValueError("word cues overlap after alignment; manual review required")
        gs=graphemes(w["text"]);ranges=syllable_ranges(gs,language)
        w["syllables"]=[{"text":"".join(gs[a:b]),"start":float(w["glyphOnsets"][a]),
                         "end":float(w["glyphOnsets"][b] if b<len(gs) else w["end"])} for a,b in ranges]
    return words,details


def validate_words(words, expected, duration):
    if not isinstance(words,list) or [w.get("text") for w in words]!=expected:
        raise ValueError("words do not match exact supplied lyric tokens (case and punctuation preserved)")
    prev=0.
    def finite(x):return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
    for w in words:
        start=w.get("start");end=w.get("end")
        if not(finite(start) and finite(end) and prev-1e-5<=start<end<=duration+.025):
            raise ValueError(f"invalid or overlapping timing: {w['text']!r} {start} {end}")
        gs=graphemes(w["text"])
        g=w.get("glyphOnsets")
        if g is not None:
            if len(g)!=len(gs) or not all(finite(t) and start-1e-5<=t<=end+1e-5 for t in g) or any(a>b+1e-8 for a,b in zip(g,g[1:])):
                raise ValueError(f"invalid glyphOnsets {w['text']!r}")
        sy=w.get("syllables")
        if sy is not None:
            if not sy or "".join(q["text"] for q in sy)!=w["text"]:
                raise ValueError(f"syllables do not reconstruct {w['text']!r}")
            p=start
            for q in sy:
                if not(finite(q["start"]) and finite(q["end"]) and p-1e-5<=q["start"]<q["end"]<=end+1e-5):
                    raise ValueError(f"invalid syllable cue {q!r}")
                p=q["end"]
        prev=end


def export(out, config, rows, words, report):
    out.mkdir(parents=True,exist_ok=True)
    merged=dict(config)
    import hashlib
    report=dict(report);report['audio_sha256']=hashlib.sha256(Path(config['audio']).read_bytes()).hexdigest()
    merged.update(lyrics=rows,words=words,alignmentReport={k:v for k,v in report.items() if k not in ("details","asr")})
    write_json(out/"timed_lines.json",merged)
    write_json(out/"alignment_report.json",report)
    write_json(out/"word_timings.json",[[w["text"],w["start"],w["end"]] for w in words])
    write_json(out/"grapheme_ctc.json",[[w["text"],w["glyphOnsets"]] for w in words if "glyphOnsets" in w])
    write_json(out/"syllable_ctc.json",[[w["text"],[[s["text"],s["start"],s["end"]] for s in w["syllables"]]] for w in words if "syllables" in w])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config",required=True,help="project JSON with local audio and exact lyric rows")
    p.add_argument("--out",required=True)
    p.add_argument("--model",help="local 16k waveform-to-CTC ONNX model")
    p.add_argument("--vocab",help="local model token IDs JSON")
    p.add_argument("--emissions",help="local precomputed .npz with logits/seconds, no model required; candidate only")
    p.add_argument("--stem",help="local separated vocal audio, identity timebase and duration")
    p.add_argument("--mdx-model",help="optional local Kim_Vocal_2-compatible MDX ONNX")
    p.add_argument("--asr-model",help="optional local faster-whisper model directory (no downloads)")
    p.add_argument("--manual-cues",help="JSON containing reviewed exact word/syllable/glyph cues")
    p.add_argument("--confirmed-manual",action="store_true",help="assert the supplied manual timings have been reviewed by a listener")
    p.add_argument("--language",default=None)
    p.add_argument("--blank-id",type=int)
    p.add_argument("--word-separator",default="auto")
    p.add_argument("--stride",type=int,default=320)
    p.add_argument("--frame-center",type=int,default=200)
    p.add_argument("--threads",type=int,default=2)
    p.add_argument("--pitch-factor",type=float,default=.85)
    p.add_argument("--no-pitch-pass",action="store_true")
    p.add_argument("--no-input-normalization",action="store_true")
    args=p.parse_args()
    cp=local_file(args.config);config=read_json(cp);language=args.language or config.get("language") or ""
    rows=config["lyrics"];tokens=lyrics_tokens(rows);words0=[w for _,w in tokens]
    audio_path=local_file(config["audio"],cp.parent)
    # Resolve audio in output so moving the timed config does not break relative paths.
    config=dict(config);config["audio"]=str(audio_path)
    audio=decode_audio(audio_path);duration=len(audio)/SR;out=Path(args.out)
    if args.manual_cues:
        manual=read_json(local_file(args.manual_cues));words=manual["words"] if isinstance(manual,dict) else manual
        if isinstance(manual,dict) and "lyrics" in manual and manual["lyrics"]!=rows:raise ValueError("manual lyric rows mismatch")
        validate_words(words,words0,duration)
        detailed=all("glyphOnsets" in w and "syllables" in w for w in words)
        status="manual_confirmed" if args.confirmed_manual and detailed else "review_required"
        report={"status":status,"method":"user_reviewed_manual" if args.confirmed_manual else "manual_unconfirmed",
                "duration":duration,"warnings":[] if detailed else ["Missing glyph/syllable cues; fill by reviewed pronunciation timings before rendering."],
                "source":"user-provided audio and text","manual_confirmation":args.confirmed_manual,"language":language,
                "note":"Accuracy is not inferred from a manual-cues file; caller owns its review."}
        export(out,config,rows,words,report)
        return 0 if status=="manual_confirmed" else 2
    if not args.vocab or not(args.model or args.emissions):raise ValueError("automatic mode requires --vocab plus --model or --emissions")
    if args.stem and args.mdx_model:raise ValueError("choose --stem OR --mdx-model")
    vocab,blank=parse_vocab(local_file(args.vocab),args.blank_id)
    encoded=encode_words(words0,vocab,blank,args.word_separator);labels,refs,original,sep=encoded
    stem=None
    if args.stem:stem=decode_audio(local_file(args.stem))
    elif args.mdx_model:stem=separate_mdx(audio_path,local_file(args.mdx_model),max(1,args.threads))
    if stem is not None:
        if abs(len(stem)-len(audio))>int(.035*SR):raise ValueError("stem length differs from original clip; align externally first")
        if len(stem)<len(audio):stem=np.pad(stem,(0,len(audio)-len(stem)))
        stem=stem[:len(audio)]
    passes=[]
    if args.emissions:
        data=np.load(local_file(args.emissions),allow_pickle=False);ll=logsoftmax(data["logits"]);ts=np.asarray(data["seconds"],float)
        if ts[0]<0 or ts[-1]>duration+.025:raise ValueError("emissions timeline outside audio")
        passes=[("supplied_emissions",ll,ts)]
    else:
        sess=ort_session(local_file(args.model),max(1,args.threads))
        feeds=[("vocal_stem",stem,1.)] if stem is not None else []
        feeds.append(("raw_mix",audio,1.))
        if not args.no_pitch_pass:
            if not .60<=args.pitch_factor<=1.4:raise ValueError("pitch-factor outside .60–1.40")
            alt,factor=pitch_variant(stem if stem is not None else audio,args.pitch_factor)
            feeds.append(("pitch_variant",alt,factor))
        for name,y,factor in feeds:
            ll,t=emissions(y,sess,args.stride,args.frame_center,input_normalize=not args.no_input_normalization)
            t=t*factor;valid=(t>=0.)&(t<duration)
            passes.append((name,ll[valid],t[valid]))
    paths=[];pass_metrics=[];expected=" ".join(words0)
    for name,ll,t in passes:
        if ll.shape[1]<=max(vocab.values()):raise ValueError("model output dimension does not cover vocabulary")
        path,score=ctc_align(ll,t,labels,blank);paths.append(path)
        greedy=greedy_text(ll,vocab,blank,sep)
        pass_metrics.append({"name":name,"normalized_path_score":score,"mean_token_posterior":float(np.mean([q["posterior"] for q in path])),
                     "greedy_hit_rate":float(np.mean([q["greedy"] for q in path])),
                     "unprompted_ctc_text":greedy,"ctc_text_agreement":agreement(expected,greedy)})
    words,details=token_words(encoded,paths,duration,language,stem,[nm for nm,_,_ in passes])
    validate_words(words,words0,duration)
    speech=asr_passes(stem if stem is not None else audio,local_file(args.asr_model,directory=True),language,expected,max(1,args.threads)) if args.asr_model else None
    conf=np.asarray([w["confidence"] for w in words]);worst_spread=max(d["max_pass_spread"] for d in details)
    unprompted=float(speech["unprompted"]["agreement"]) if speech else None
    best_ctc=max(m["ctc_text_agreement"] for m in pass_metrics)
    # Conservative heuristic quality gate (not a calibrated probability).
    reasons=[]
    if len(paths)<2:reasons.append("single acoustic pass")
    if float(np.median(conf))<.50 or float(np.min(conf))<.27:reasons.append("weak token confidence")
    if worst_spread>.35:reasons.append("cross-pass cue disagreements >350 ms")
    if unprompted is None:reasons.append("no independent unprompted ASR check")
    elif unprompted<.55:reasons.append("unprompted ASR text differs substantially from supplied text")
    if best_ctc<.45:reasons.append("unprompted CTC character decode weak")
    if args.emissions:reasons.append("precomputed emissions not independently verified against audio")
    if any(len(w["glyphOnsets"])>1 and w["end"]-w["start"]<.06 for w in words):reasons.append("unlikely very short multi-grapheme word")
    status="auto_candidate" if not reasons else "review_required"
    report={"status":status,"duration":duration,"method":"local CTC monotonic Viterbi + cross-pass consensus",
            "source":"user-provided audio/text only","language":language,"stem_used":stem is not None,
            "warnings":reasons,"mean_word_confidence":float(np.mean(conf)),"median_word_confidence":float(np.median(conf)),
            "min_word_confidence":float(np.min(conf)),"max_pass_spread_seconds":float(worst_spread),
            "pass_metrics":pass_metrics,"asr":speech,"details":details,
            "note":"Confidence is a heuristic acoustic/path agreement, not calibrated timing accuracy. Guided ASR is never independent evidence. Even auto_candidate requires preview listening before final delivery. Do not force missing lyrics, fill instrumental gaps, or change exact words."}
    export(out,config,rows,words,report)
    return 0 if status=="auto_candidate" else 2


if __name__=="__main__":
    try:sys.exit(main())
    except (ValueError,KeyError,FileNotFoundError,ImportError,subprocess.CalledProcessError) as ex:
        print("ALIGNMENT FAILED:",ex,file=sys.stderr);sys.exit(1)
