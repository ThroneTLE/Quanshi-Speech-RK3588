import sys
import unittest
import tempfile
import wave
from pathlib import Path
from bench import measure
from rk3588.native.eco_verify5 import generate


class Fake:
    def __init__(self):
        self.runtime = self

    def clear_kv_cache(self, flag, *args):
        self.length = args[0][0] if args else 0

    def get_kv_cache_size(self, n):
        return [self.length]

    def verify(self, z, first=False):
        self.length += len(z)
        if first:
            return [501]
        return [{501:502, 502:503, 503:151645}.get(t, 999) for t in z]


class TestDecode(unittest.TestCase):
    def test_matched(self):
        r = generate(Fake(), [1,2], [501,502,503])
        self.assertEqual(r["ids"], [501,502,503,151645])
        self.assertEqual(r["accepted"], 2)

    def test_rollback(self):
        r = generate(Fake(), [1,2], [501,777,503])
        self.assertEqual(r["ids"], [501,502,503,151645])
        self.assertEqual(r["rollback"], 1)

    def test_context(self):
        with self.assertRaises(ArithmeticError):
            generate(Fake(), [1]*2047, [501,502,503])

    def test_cli(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as d:
            p = Path(d)/"clip a.wav"
            with wave.open(str(p),"wb") as f:
                f.setparams((1,2,16000,0,"NONE","NONE"))
                f.writeframes(bytes(32000))
            r=measure([p],[sys.executable,"-B","-c","import sys,os;assert os.path.isfile(sys.argv[1])","{wav}"],1)
            self.assertEqual(r["audio_s_per_round"],1)
            self.assertNotIn(str(p), str(r))
            with self.assertRaises(RuntimeError):
                measure([p],[sys.executable,"-c","raise SystemExit(1)","{wav}"],1)


class TestGuard(unittest.TestCase):
    def test_reject(self):
        from rk3588.native.eco_verify5 import rejection
        for hits, n, reason in [(1,2,"insufficient_evidence"),(2,4,"low_accept"),(3,4,""),(4,3,"insufficient_evidence")]:
            self.assertEqual(rejection(dict(ids=[1,151645],accepted=hits,guesses=n)),reason)
        self.assertEqual(rejection(dict(ids=[1],accepted=5,guesses=5)),"invalid_eos")

    def test_fence(self):
        import threading
        event=threading.Event()
        generate(Fake(),[1],[501,502,503],prefilled=event)
        self.assertTrue(event.is_set())

    def test_special(self):
        bad=Fake()
        bad.verify=lambda *args:[151645]
        with self.assertRaises(ArithmeticError):
            generate(bad,[1],[501,502])

class TestAnchor(unittest.TestCase):
    def test_weak_anchor(self):
        static = generate(Fake(), [1], [501,777,888,503], span=4)
        short = generate(Fake(), [1], [501,777,888,503], span=4, adaptive=True)
        self.assertEqual(static['ids'], short['ids'])
        self.assertLess(short['guesses'], static['guesses'])
        self.assertEqual(short['rollback'], 1)
