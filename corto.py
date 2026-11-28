#!/usr/bin/env python3
"""corto — cut the noise your AI coding agent reads from long media commands.

Runs a command, saves the FULL output to a log file, and prints only what an agent needs:
errors, warnings (similar ones grouped), results (done/ok, ids, loudness, durations) and the last lines.
Keeps the command's exit code. No network, no telemetry, no dependencies (Python 3.9+).

    corto ffmpeg -i in.mp4 -c:v libx264 out.mp4
    corto 'cd project && npx hyperframes render -o out.mp4'
    corto --lines 80 npx remotion render ...
    corto --full            # print the last full log (only when you really need it)

Profiles are picked from the command: ffmpeg/ffprobe, HyperFrames, Remotion, yt-dlp, Python scripts, curl, pip/npm.
Full logs: ~/.cache/corto/YYYYMMDD-HHMMSS_<pid>_<name>.log (last 200 kept).
"""
from __future__ import annotations

import os
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

LOG_DIR = Path.home() / ".cache" / "corto"
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07")

# lines ALWAYS kept (results and problems; English + Italian keywords)
KEEP = re.compile(
    r"error|errore|failed|fail\b|exception|traceback|warning|warn\b|attenzione|avviso|denied|forbidden|"
    r"not found|no such file|invalid|cannot|impossibile|manca|timeout|killed|"
    r"\bdone\b|\bfinished\b|\bsaved\b|\bcreated\b|uploaded|render complete|\bfatto\b|\bok\b|caricato|programmat|scaricat|salvat|creat[oa]|pronto|"
    r"integrated|true peak|lufs|duration:|durata|\d+(\.\d+)? ?s\b.*(battute|inquadrature)|"
    r"https?://|videoid|\bid\b[:=]", re.I)

# noise dropped ALWAYS, even if it contains a 'keep' word (timeout, http, id...)
ALWAYS_NOISE = re.compile(
    r"^\s*(\[(INFO|DEBUG|TRACE)\]|\[initSession|\[engine\] fast capture|Continuing render despite|@hf-progress|[█░▓▒]+\s*\d+%|│\s*$|◇\s*Browser:|Parallel drawElement|"
    r"\[libx26[45] @ \w+\] (264 - core|frame [IPB]|mb [IPB]|8x8|coded y|i16|i8|i4|Weighted|ref [PB]|kb/s:|consecutive|direct mvs|using SAR)|"
    r"CPB properties|\[out#\d|video:\d+KiB|Input (Threshold|LRA)|Output (Integrated|True Peak|LRA|Threshold)|"
    r"Normalization Type|Target Offset)", re.I)

# noise per profile
NOISE = {
    "ffmpeg": re.compile(
        r"^\s*(ffmpeg version|built with|configuration:|lib(av|sw|post)\w*\s+\d|"
        r"Metadata:|(major_brand|minor_version|compatible_brands|encoder|creation_time|handler_name|vendor_id|"
        r"timecode|com\.apple)\s*:|Side data:|Stream mapping:|Stream #\d+:\d+ ->|Press \[q\]|"
        r"frame=\s*\d+|size=\s*\S+ time=|\[libx26[45] @|x26[45] \[info\]|\[aac @|\[mp4 @|\[mov,mp4|"
        r"Output #|Input #|\s*Stream #|\s*Chapter #|\s*title\s*:|Guessed Channel Layout|"
        r"\[Parsed_\w+.*\] (n:|pts|Summary)|cpu capabilities|profile High|using cpu|"
        r"Input (Threshold|LRA)|Output (Integrated|True Peak|LRA|Threshold)|Normalization Type|Target Offset)", re.I),
    "hyperframes": re.compile(
        r"^\s*(\[INFO\]|\[DEBUG\]|\[BrowserManager\]|\[Compiler\]|\[hyperframes\] browserGpuMode|"
        r"Keep editing|npm (warn|notice)|.*\d+(\.\d+)?%\s*(\||$)|.*frames? \d+/\d+|capturing|rendering frame|"
        r"⠋|⠙|⠹|⠸|⠼|⠴|⠦|⠧|⠇|⠏)", re.I),
    "remotion": re.compile(r"^\s*(Rendered \d+/\d+|Encoded \d+/\d+|Bundling \d+%|Getting composition|Copying public dir|\+\s+\d+ms)", re.I),
    "ytdlp": re.compile(r"^\s*(\[download\]\s+\d+(\.\d+)?%|\[youtube\] \w+: Downloading|\[info\] |\[hlsnative\])", re.I),
    "python": re.compile(r"^\s*((\d{1,3}%\s*)+|Uploading|.*it/s\]|\s*\d+/\d+ \[)", re.I),
    "curl": re.compile(r"^\s*(% Total|\s*Dload|\s*\d+\s+\d+[kMG]?\s+\d+)", re.I),
    "pip": re.compile(r"^\s*(Requirement already satisfied|Collecting|Downloading|Using cached|━|npm (warn|notice)|added \d+ packages|\d+ packages are looking)", re.I),
}


def profiles_for(cmd: str) -> list[str]:
    c = cmd.lower()
    p = []
    if re.search(r"\bff(mpeg|probe)\b", c): p.append("ffmpeg")
    if "hyperframes" in c or re.search(r"\bnpx\b", c) or "render" in c: p.append("hyperframes")
    if re.search(r"\bpython", c): p += ["python", "ffmpeg", "hyperframes"]   # scripts often wrap ffmpeg and renderers
    if "remotion" in c: p.append("remotion")
    if re.search(r"yt-dlp|youtube-dl", c): p.append("ytdlp")
    if re.search(r"\bcurl\b", c): p.append("curl")
    if re.search(r"\b(pip|npm|uv)\b", c): p.append("pip")
    return p or ["ffmpeg", "hyperframes", "python"]


def clean(text: str) -> list[str]:
    text = ANSI.sub("", text)
    lines = []
    for r in text.split("\n"):
        if "\r" in r:                        # progress bars: keep only the last state
            r = [x for x in r.split("\r") if x.strip()][-1:] or [""]
            r = r[0]
        lines.append(r.rstrip())
    return lines


def compress(lines: list[str], profili: list[str], limit: int) -> tuple[list[str], int]:
    noise = [NOISE[p] for p in profili if p in NOISE]
    kept, dropped, prev, repeats = [], 0, None, 0
    for r in lines:
        if not r.strip():
            continue
        if ALWAYS_NOISE.search(r):
            dropped += 1; continue
        imp = bool(KEEP.search(r))
        if not imp and any(x.search(r) for x in noise):
            dropped += 1; continue
        key = re.sub(r'"[^"]*"|\d+(\.\d+)?', "#", r)   # lines equal except numbers/quoted names -> one line
        if key == prev:
            repeats += 1; dropped += 1; continue
        if repeats:
            kept[-1] += f"   (×{repeats + 1} similar)"; repeats = 0
        kept.append(r[:400] + (" …" if len(r) > 400 else "")); prev = key
    if repeats and kept:
        kept[-1] += f"   (×{repeats + 1} similar)"
    if len(kept) <= limit:
        return kept, dropped
    # too many: head + important lines + tail
    head, tail = kept[:8], kept[-max(12, limit // 3):]
    middle = [r for r in kept[8:-len(tail)] if KEEP.search(r)]
    room = max(0, limit - len(head) - len(tail))
    if len(middle) > room:
        middle = middle[:room // 2] + [f"… ({len(middle) - room} important lines omitted) …"] + middle[-(room - room // 2):]
    omitted = len(kept) - len(head) - len(tail) - len(middle)
    return head + ([f"… {omitted} lines omitted (full log below) …"] if omitted > 0 else []) + middle + tail, dropped + max(0, omitted)


def main(argv: list[str]) -> int:
    limit = 40
    if argv[:1] == ["--full"]:
        f = Path(argv[1]) if len(argv) > 1 else max(LOG_DIR.glob("*.log"), key=os.path.getmtime)
        sys.stdout.write(f.read_text(errors="replace")); return 0
    if argv[:1] == ["--lines"]:
        limit, argv = int(argv[1]), argv[2:]
    if argv[:1] == ["--"]:
        argv = argv[1:]
    if not argv:
        print(__doc__); return 2
    cmd = argv[0] if len(argv) == 1 else " ".join(shlex.quote(a) for a in argv)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"[^a-z0-9]+", "_", Path(shlex.split(cmd)[0] if cmd.strip() else "cmd").name.lower())[:20]
    log = LOG_DIR / f"{time.strftime('%Y%m%d-%H%M%S')}_{os.getpid()}_{name}.log"
    t0 = time.time()
    with open(log, "w", errors="replace") as fl:
        p = subprocess.run([os.environ.get("SHELL") or "/bin/sh", "-c", cmd], stdout=fl, stderr=subprocess.STDOUT)
    text = log.read_text(errors="replace")
    lines = clean(text)
    out, dropped = compress(lines, profiles_for(cmd), limit)
    print("\n".join(out))
    before, after = len(text), len("\n".join(out))
    status = "ok" if p.returncode == 0 else f"EXIT {p.returncode}"
    print(f"[corto] {status} · {time.time() - t0:.0f} s · {len(lines)}→{len(out)} lines, {before}→{after} chars ({(after - before) * 100 // max(before, 1):+d}%) · log: {log}")
    old = sorted(LOG_DIR.glob("*.log"), key=os.path.getmtime)[:-200]
    for v in old: v.unlink(missing_ok=True)
    return p.returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
