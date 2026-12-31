"""Neutral tests: excerpt matching and review-only structural invariants."""
import unittest
import numpy as np
from align import encode_words,token_words,validate_words
from clip_match import infer_excerpt
from align_excerpt import asr_cues

def view(name,words):
    return {"name":name,"segments":[{"words":[{"text":w,"start":a,"end":b,"probability":.98} for w,a,b in words]}]}
class Tests(unittest.TestCase):
    def test_case_and_contraction(self):
        ids,refs,*_=encode_words(["Don't"],{"D":1,"O":2,"N":3,"T":4,"'":5,"<pad>":0},0)
        self.assertEqual(ids.tolist(),[1,2,3,5,4])
    def test_conflicting_ctc_paths_nonzero(self):
        # Different high-posterior path at each token used to collapse the
        # 2nd word into the first one's end time.
        e=encode_words(["A","B"],{"a":1,"b":2,"<pad>":0},0,separator="none")
        def t(a,b,p):return {"start":a,"end":b,"posterior":p,"greedy":True}
        p1=[t(.1,.2,.01),t(.3,.4,.99)]
        p2=[t(1.,1.1,.99),t(1.2,1.3,.01)]
        w,d=token_words(e,[p1,p2],2.,"en",None,["early","late"])
        validate_words(w,["A","B"],2.)
        self.assertTrue(all(q["end"]>q["start"] for q in w))
        self.assertGreater(d[0]["max_pass_spread"],.35)
    def test_clip_begins_mid_song(self):
        rows=["Welcome now dear stranger","Count the quiet stars","Leave the lantern here","Good night little forest"]
        o=[("Count",.4,.7),("the",.7,.8),("quiet",.8,1.2),("stars",1.2,1.6),
           ("Leave",2.0,2.2),("the",2.2,2.4),("lantern",2.4,2.9),("here",2.9,3.3)]
        m=infer_excerpt(rows,[view("a",o),view("b",o)],5.)
        self.assertEqual([r["text"] for r in m["rows"]],rows[1:3])
        self.assertEqual(m["status"],"review_required")
        for r in m["rows"]:validate_words(asr_cues(r),r["tokens"],5.)
    def test_repeats_require_distinct_observation(self):
        text="Count the quiet stars";words=text.split()
        o=[(w,i*.4,(i+1)*.4) for i,w in enumerate(words+words)]
        m=infer_excerpt([text],[view("a",o)],4.)
        self.assertEqual(len(m["rows"]),2)
    def test_context_gap_requires_observed_distinct_anchor(self):
        r=["Follow the quiet river","Carry the blue lantern","Watch the moon rise slowly"]
        def evidence(mid):
            text="Follow the quiet river "+mid+" Watch the moon rise slowly"
            return [view("v",[(w,i*.3,(i+1)*.3) for i,w in enumerate(text.split())])]
        m=infer_excerpt(r,evidence("no cold lantern"),5.)
        self.assertEqual([q["text"] for q in m["rows"]],r)
        self.assertEqual(m["status"],"review_required")
        self.assertEqual(m["rows"][1]["contextEvidence"]["exact_anchor_count"],1)
        n=infer_excerpt(r,evidence("far red mountain"),5.)
        self.assertNotIn(r[1],[q["text"] for q in n["rows"]])
    def test_zero_length_asr_not_evidence(self):
        text="Count the quiet stars";m=infer_excerpt([text],[view("a",[(w,2.,2.) for w in text.split()])],4.)
        self.assertFalse(m["rows"])
if __name__=="__main__":unittest.main()
