"""Neutral synthetic fixtures. Tests CTC DP/schema/gates, not singing recognition."""
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import wave
import numpy as np
from align import ctc_align, encode_words, graphemes, lyrics_tokens, logsoftmax, syllable_ranges, validate_words

WORDS=["Halo", "dunia", "saat", "pagi."]
ROWS=["Halo dunia","saat pagi."]
VOCAB={c:i+1 for i,c in enumerate("abcdefghijklmnopqrstuvwxyz|")}
VOCAB["[PAD]"]=0

class TestCore(unittest.TestCase):
    def test_repeated_ctc_label(self):
        labels=np.array([1,1,2],dtype=int)
        ids=[0,0,1,1,0,1,0,2,2,0,0]
        logits=np.full((len(ids),3),-8.)
        logits[np.arange(len(ids)),ids]=8.
        t=np.arange(len(ids))*.02+.0125
        aligned,score=ctc_align(logsoftmax(logits),t,labels,0)
        self.assertEqual(len(aligned),3)
        self.assertLessEqual(aligned[0]["end"],aligned[1]["start"])
        self.assertTrue(all(q["posterior"]>.99 for q in aligned))
        self.assertAlmostEqual(aligned[2]["start"],t[7]-.01,places=5)
    def test_short_clip_refused(self):
        with self.assertRaises(ValueError):
            ctc_align(np.zeros((2,3)),np.array([.01,.03]),np.array([1,1]),0)
    def test_punctuation_and_syllables(self):
        enc=encode_words(WORDS,VOCAB,0)
        self.assertTrue(all(ref is None or ref[2]!="." for ref in enc[1]))
        gs=graphemes("meninggalkan")
        sg=["".join(gs[a:b])for a,b in syllable_ranges(gs,"id")]
        self.assertEqual(sg,["me","ning","gal","kan"])
    def test_semantic_unknown_refused(self):
        with self.assertRaises(ValueError):encode_words(["Hello","2026"],VOCAB,0)
    def test_manual_validation(self):
        with self.assertRaises(ValueError):
            validate_words([{"text":"Helo","start":1.,"end":2.}],["Halo"],3.)
        with self.assertRaises(ValueError):
            validate_words([{"text":"Halo","start":0.,"end":1.,"glyphOnsets":[.1,.3,.2,.8]}],["Halo"],3.)

class TestCLI(unittest.TestCase):
    def test_cli_candidate_gate_and_reviewed_manual(self):
        with tempfile.TemporaryDirectory() as root:
            a=Path(root)
            # Quiet non-musical test pulses, no real recording or copyrighted content.
            duration=6.;sr=16000;y=np.zeros(int(duration*sr),np.float32)
            for off in (1.,2.,3.,4.):
                i=int(off*sr);y[i:i+100]=.02
            with wave.open(str(a/"fixture.wav"),"wb") as f:
                f.setnchannels(1);f.setsampwidth(2);f.setframerate(sr);f.writeframes((y*32767).astype("<i2").tobytes())
            cfg={"title":"Alignment fixture","audio":"fixture.wav","lyrics":ROWS,"language":"id"}
            (a/"project.json").write_text(json.dumps(cfg))
            (a/"vocab.json").write_text(json.dumps(VOCAB))
            enc=encode_words(WORDS,VOCAB,0)
            labels=enc[0];n=300;t=np.arange(n)*.02+.01
            idx=18+np.arange(len(labels))*6
            logits=np.full((n,max(VOCAB.values())+1),-7.,np.float32);logits[:,0]=7.
            for i,token in zip(idx,labels):
                logits[i:i+2,0]=-7.;logits[i:i+2,token]=7.
            np.savez(a/"emissions.npz",logits=logits,seconds=t)
            script=str(Path(__file__).with_name("align.py"))
            cmd=[sys.executable,script,"--config",str(a/"project.json"),"--vocab",str(a/"vocab.json"),
                 "--emissions",str(a/"emissions.npz"),"--out",str(a/"out")]
            x=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(x.returncode,2,x.stderr)
            timed=json.loads((a/"out/timed_lines.json").read_text())
            self.assertEqual(timed["lyrics"],ROWS)
            self.assertEqual([w["text"] for w in timed["words"]],WORDS)
            self.assertEqual(timed["alignmentReport"]["status"],"review_required")
            validate_words(timed["words"],WORDS,duration)
            # Explicit manual confirmation tests only preservation/validation, not acoustic accuracy.
            cmd=[sys.executable,script,"--config",str(a/"project.json"),"--manual-cues",
                 str(a/"out/timed_lines.json"),"--confirmed-manual","--out",str(a/"confirmed")]
            x=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(x.returncode,0,x.stderr)
            confirmed=json.loads((a/"confirmed/timed_lines.json").read_text())
            self.assertEqual(confirmed["words"],timed["words"])
            self.assertEqual(confirmed["alignmentReport"]["status"],"manual_confirmed")

if __name__=="__main__": unittest.main(verbosity=2)
