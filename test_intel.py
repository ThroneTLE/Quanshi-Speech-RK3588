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
