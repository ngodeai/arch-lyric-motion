#!/usr/bin/env python3
"""Optional offline draft from the user's uploaded audio. Never auto-approved."""
import argparse
import json
from pathlib import Path
from align import local_file, decode_audio, write_json, np


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--audio",required=True)
    p.add_argument("--stem",help="pre-separated local vocal file with the identical timebase")
    p.add_argument("--asr-model",required=True,help="local faster-whisper checkpoint folder")
    p.add_argument("--language",default=None)
    p.add_argument("--out",required=True)
    p.add_argument("--threads",type=int,default=2)
    a=p.parse_args()
    source=local_file(a.audio);x=decode_audio(source)
    if a.stem:
        stem=decode_audio(local_file(a.stem))
        if abs(len(stem)-len(x))>560:raise ValueError("stem duration does not match source")
        x=stem
    from faster_whisper import WhisperModel
    m=WhisperModel(str(local_file(a.asr_model,directory=True)),device="cpu",compute_type="int8",cpu_threads=max(1,a.threads),local_files_only=True)
    segs,info=m.transcribe(x.astype(np.float32),language=a.language,temperature=0,beam_size=5,
                           condition_on_previous_text=False,word_timestamps=True,vad_filter=False,no_speech_threshold=.6,log_prob_threshold=-1.0)
    items=[]
    for s in segs:
        items.append({"start":float(s.start),"end":float(s.end),"text":s.text.strip(),
                      "avg_logprob":float(s.avg_logprob),"no_speech_probability":float(s.no_speech_prob),
                      "words":[{"text":w.word,"start":float(w.start),"end":float(w.end),"probability":float(w.probability)}
                               for w in (s.words or [])]})
    result={"status":"review_required","source":"user-provided audio only","audio":str(source),
            "language":info.language,"draft_lyrics":[s["text"] for s in items if s["text"]],
            "segments":items,
            "warning":"Unprompted draft only. Verify lyrics and clip boundaries by listening; ASR may hallucinate or omit sung words. Do not auto-transfer draft_lyrics to a render configuration."}
    write_json(Path(a.out),result)
    print("Draft saved: review_required")
    return 2


if __name__=="__main__":
    raise SystemExit(main())
