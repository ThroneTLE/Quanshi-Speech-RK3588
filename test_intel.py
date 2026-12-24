import json
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
import wave

CLI = Path(__file__).resolve().parent / "intel/transcribe"
prepare = runpy.run_path(str(CLI))["prepare"]


class AudioGate(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def wav(self, suffix):
        path = self.root / "测试 音频.wav"
        with wave.open(str(path), "wb") as f:
            f.setparams((1, 2, 16000, 0, "NONE", ""))
            f.writeframes(bytes(160000) + suffix)
        return path

    def test_last_sample_is_quiet_not_silent(self):
        self.assertFalse(prepare(self.wav(b"\x01\x00"), self.root / "out.wav"))

    def test_all_zero(self):
        path = self.wav(b"")
        result = subprocess.run([CLI, "--json", path, path], check=True,
                                stdout=subprocess.PIPE)
        rows = list(map(json.loads, result.stdout.splitlines()))
        self.assertEqual(len(rows), 2)
        for row in rows:
            self.assertTrue(row["silence"])
            self.assertEqual(row["text"], "")
            self.assertEqual(row["segments"], [])

    def test_bad_input_is_not_silence(self):
        result = subprocess.run([CLI, "--json", self.root / "missing.wav"],
                                capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("error", json.loads(result.stdout))


class Guard(unittest.TestCase):
    def test_sensitive(self):
        veto = runpy.run_path(str(CLI))["fallback_reason"]
        row = {"text": "天气晴朗", "segments": [
            {"t0_ms": 0, "t1_ms": 1500, "speaker_id": 1}]}
        self.assertIsNone(veto(row, 2000))
        for text in ("", "不要关门", "现在是12点", "一百元", "天气天气天气"):
            self.assertTrue(veto(dict(row, text=text), 2000))
        self.assertTrue(veto(row, 1000))
        self.assertTrue(veto(dict(row, error="truncated"), 2000))

    def test_cache_is_exact_and_bounded(self):
        from collections import OrderedDict
        from unittest.mock import Mock
        recognize = runpy.run_path(str(CLI))["recognize"]
        infer = Mock(return_value={"text": "有效结果"})
        recognize.__globals__["infer"] = infer
        cache = OrderedDict()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.wav"
            for i in range(1, 11):
                with wave.open(str(path), "wb") as w:
                    w.setparams((1, 2, 16000, 0, "NONE", ""))
                    w.writeframes(bytes([i, 0]))
                recognize(None, path, False, cache)
                self.assertTrue(recognize(None, path, False, cache)["cached"])
        self.assertEqual(len(cache), 8)
        self.assertEqual(infer.call_count, 10)


class Scoring(unittest.TestCase):
    def test_cer(self):
        funcs = runpy.run_path(str(CLI.parent / "score_zh.py"))
        clean, dist = funcs["clean"], funcs["distance"]
        self.assertEqual(clean(" 测 试，Ａ１。"), "测试a1")
        self.assertEqual(dist("天气不错", "天气错"), 1)
        self.assertEqual(dist("十一", "11"), 2)
        self.assertEqual(dist("测试", "测式啊"), 2)


class SequentialInput(unittest.TestCase):
    def test_finish_before_next_input(self):
        from unittest.mock import patch, MagicMock
        import sys
        main = runpy.run_path(str(CLI))["main"]
        events = []
        proc = MagicMock()
        proc.returncode = 0
        main.__globals__.update(
            worker=lambda args: proc,
            prepare=lambda name, path: events.append(("read", name)),
            recognize=lambda *args: {"text": "ok"},
            emit=lambda row, args: events.append(("done", row["file"])),
        )
        with patch.object(sys, "argv", [str(CLI), "--hybrid", "first", "second"]):
            self.assertEqual(main(), 0)
        self.assertEqual(events, [("read", "first"), ("done", "first"),
                                  ("read", "second"), ("done", "second")])
