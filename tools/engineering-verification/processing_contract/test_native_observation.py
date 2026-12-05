"""Native local integration for accounting over one self-generated MP4."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from .media_observation import observe_tool_output, evaluate_media
from .test_accounting import ORACLE, EVENTS, OUTPUTS


class NativeObservationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        artifact = Path(tmp.name) / "sample.mp4"
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi",
                        "-i", "color=c=blue:s=32x32:r=25", "-t", "0.4", "-threads", "1",
                        "-c:v", "mpeg4", "-movflags", "+faststart", str(artifact)], check=True, timeout=10)
        cls.data = artifact.read_bytes()
        cls.tool = subprocess.run(["ffprobe", "-v", "error", "-protocol_whitelist", "pipe",
                              "-select_streams", "v:0", "-show_entries", "stream=codec_type,duration",
                              "-of", "json", "-i", "pipe:0"], input=cls.data, capture_output=True, timeout=10)

    def report(self, observed, end_ms=500):
        digest = hashlib.sha256(self.data).hexdigest()
        out = [{**OUTPUTS[0], "sha256":digest, "end_ms":end_ms}]
        oracle = [{**ORACLE[0],"end_ms":end_ms}, ORACLE[1]]
        return evaluate_media(oracle, EVENTS, out, observed, complete=True, duration_tolerance_ms=20)

    def observation(self):
        return observe_tool_output(self.data,self.tool.stdout, self.tool.returncode)

    def test_native_duration_matches_declared_interval(self):
        observation = self.observation()
        self.assertEqual(observation["duration_ms"],400)
        self.assertEqual(self.report({"out-1":observation})["status"],"PASS")

    def test_real_native_observation_detects_false_interval(self):
        checked = self.report({"out-1":self.observation()},end_ms=420)
        self.assertEqual(checked["status"],"FAIL")
        self.assertIn("VIDEO_DURATION_MISMATCH",{x["code"] for x in checked["findings"]})

    def test_revocation_of_observation_blocks(self):
        self.assertEqual(self.report({})["status"], "BLOCKED")
        with self.assertRaises(ValueError):
            observe_tool_output(self.data,self.tool.stdout,1)
        with self.assertRaises(ValueError):
            observe_tool_output(self.data,json.dumps({"streams":[]}).encode(),0)

    def test_mismatched_observed_bytes_fail_manifest_check(self):
        obs = {**self.observation(),"sha256":"f"*64}
        self.assertEqual(self.report({"out-1":obs})["status"], "FAIL")


if __name__ == "__main__":
    unittest.main()
