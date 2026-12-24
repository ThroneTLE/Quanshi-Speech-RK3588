import unittest
from types import SimpleNamespace
from resident import infer_batch


class Session:
    def run(self, clip, **opts):
        segment = SimpleNamespace(t0_ms=0, t1_ms=1, speaker_id=0, text=clip)
        return SimpleNamespace(segments=[segment])

    def run_batch(self, clips, **opts):
        self.batch = clips
        return [self.run(x) for x in clips]


class BatchTest(unittest.TestCase):
    def test_order_and_tail(self):
        session = Session()
        clips = ["long", "a", "bb"]
        self.assertEqual(infer_batch(session, clips, 2), infer_batch(session, clips, 1))
        self.assertEqual(session.batch, ["a", "bb"])

    def test_missing_result(self):
        session = Session()
        session.run_batch = lambda *a, **kw: []
        with self.assertRaises(ValueError):
            infer_batch(session, ["a", "b"], 2)
