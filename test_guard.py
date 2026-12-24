import unittest
from rk3588.native.short_guard import veto


class ShortGuard(unittest.TestCase):
    def test_minimal_pairs(self):
        for raw, candidate in [
            ("有没有", "也没有"), ("可以开机","不可以开机"),
            ("0.5 MPa","5 MPa"), ("10毫秒","10秒"), ("-5度","5度"),
            ("RK3588","RK3568"), ("关闭","开启"), ("不要改","要改"),
        ]:
            with self.subTest(raw=raw):
                self.assertTrue(veto(raw,"[0.01][S01]"+candidate+"[1.30]",1500))

    def test_format(self):
        for msg in ["", "[0.01][S02]好[1.00]", "[0.99][S01]好[0.70]",
                    "[0.50][S01]好[9.99]", "[0.00][S01]好[0.70][0.80][S02]是[1.00]"]:
            self.assertTrue(veto("好",msg,1000))

    def test_spelling(self):
        self.assertFalse(veto("模冷却 ５ MPa","[0.12][S01]膜冷却5MPa。[1.00]",1100))
        self.assertFalse(veto("落地了有没有","[0.00][S01]呃，落地了有没有。[1.20]",1300))


    def test_phrase_and_same_speaker(self):
        text = "[0.01][S01]识别效果。[0.62][0.80][S01]可以。[1.50]"
        self.assertFalse(veto("实觉效果可以",text,1600))
        self.assertEqual(veto("别开机","[0.00][S01]开机[1.00]",1100),"polarity_conflict")
        self.assertTrue(veto("好","[0.00][S01]好[0.80][0.65][S01]好[1.20]",1300))

class Fallback(unittest.TestCase):
    def test_reencode_and_restore(self):
        from rk3588.native.short_trial import full_pass, feature_mode
        from unittest.mock import patch
        import os
        class Probe:
            def run(self, *a, **kw):
                assert "READ_FEAT" not in os.environ
                assert "WRITE_FEAT" not in os.environ
                assert "MOSS_TAIL_FRAMES" not in os.environ
                raise RuntimeError("simulate failure")
        with patch.dict(os.environ, {"READ_FEAT":"previous"}):
            with feature_mode(250,"tmp"):
                self.assertNotIn("READ_FEAT", os.environ)
                self.assertEqual(os.environ["WRITE_FEAT"],"tmp")
            with self.assertRaises(RuntimeError):
                full_pass(Probe(),None)
            self.assertEqual(os.environ["READ_FEAT"],"previous")

class Affinity(unittest.TestCase):
    def test_restore_after_callback_error(self):
        from unittest.mock import patch
        from rk3588.native.short_trial import restore_affinity
        import os
        with patch.object(os, 'sched_getaffinity', side_effect=[{4,5,6,7},{5}], create=True), patch.object(os, 'sched_setaffinity', create=True) as put:
            with self.assertRaises(ArithmeticError), restore_affinity():
                raise ArithmeticError('bad KV')
            put.assert_called_once_with(0,{4,5,6,7})
