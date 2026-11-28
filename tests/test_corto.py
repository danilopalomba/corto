"""Run: python3 -m unittest discover tests"""
import importlib.util, os, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("corto", ROOT / "corto.py")
corto = importlib.util.module_from_spec(spec); spec.loader.exec_module(corto)

FFMPEG = """ffmpeg version 7.1 Copyright (c) 2000-2024 the FFmpeg developers
  built with Apple clang version 16.0.0
  configuration: --prefix=/opt/homebrew --enable-gpl
  libavutil      59. 39.100 / 59. 39.100
  libavcodec     61. 19.100 / 61. 19.100
Input #0, mov,mp4,m4a,3gp,3g2,mj2, from 'in.mp4':
  Metadata:
    major_brand     : isom
    encoder         : Lavf61.7.100
  Duration: 00:01:02.25, start: 0.000000, bitrate: 19293 kb/s
  Stream #0:0[0x1](und): Video: h264, yuv420p, 1080x1920, 30 fps
Stream mapping:
  Stream #0:0 -> #0:0 (h264 (native) -> h264 (libx264))
Press [q] to stop, [?] for help
[libx264 @ 0x1] using cpu capabilities: ARMv8 NEON
""" + "".join(f"frame={i*30} fps=60 q=28.0 size={i*100}KiB time=00:00:{i:02d}.00 bitrate=1000kbits/s speed=2x\r" for i in range(1, 60)) + """
[mp4 @ 0x2] Error writing trailer: No space left on device
"""

class Compress(unittest.TestCase):
    def test_ffmpeg_noise_removed_errors_kept(self):
        out, _ = corto.compress(corto.clean(FFMPEG), corto.profiles_for("ffmpeg -i in.mp4 out.mp4"), 40)
        text = "\n".join(out)
        self.assertIn("No space left on device", text)
        self.assertIn("Duration: 00:01:02.25", text)
        self.assertNotIn("configuration:", text)
        self.assertNotIn("frame=", text)
        self.assertLess(len(text), len(FFMPEG) // 5)

    def test_similar_lines_grouped(self):
        lines = [f'[WARN] Video "s{i}" has sparse keyframes (max interval: {i}.33s)' for i in range(12)]
        out, _ = corto.compress(lines, ["hyperframes"], 40)
        self.assertEqual(len(out), 1)
        self.assertIn("×12 similar", out[0])

    def test_long_output_keeps_head_important_and_tail(self):
        word = lambda i: "".join(chr(97 + int(d)) for d in str(i))   # distinct lines without digits
        lines = [f"compiling module {word(i)}" for i in range(500)]
        lines[250] = "Traceback (most recent call last):"
        out, _ = corto.compress(lines, ["python"], 40)
        self.assertLessEqual(len(out), 41)
        self.assertTrue(any("Traceback" in l for l in out))
        self.assertIn(f"compiling module {word(499)}", out[-1])

class Cli(unittest.TestCase):
    def run_corto(self, *args):
        env = dict(os.environ, HOME=tempfile.mkdtemp())
        return subprocess.run([sys.executable, str(ROOT / "corto.py"), *args], capture_output=True, text=True, env=env)

    def test_exit_code_is_kept(self):
        self.assertEqual(self.run_corto("exit 3").returncode, 3)

    def test_full_log_is_saved(self):
        r = self.run_corto("echo hello")
        self.assertEqual(r.returncode, 0)
        log = r.stdout.strip().split("log: ")[-1]
        self.assertIn("hello", Path(log).read_text())

if __name__ == "__main__":
    unittest.main()

