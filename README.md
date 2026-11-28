# corto

**Cut the noise your AI coding agent reads from long media commands.**

`corto` runs a command, saves the **full** output to a log file, and prints only what an agent like Claude Code actually needs: errors, warnings (similar ones grouped), results (done/ok, ids, loudness, durations) and the last lines. The exit code is preserved.

Built for video work, where tools like [RTK](https://github.com/rtk-ai/rtk) don't help: RTK is excellent for `git`, `npm`, test runners, but it passes `ffmpeg`, renderers and custom pipeline scripts through untouched.

```
$ corto 'python3 render.py'        # a real render: HyperFrames + ffmpeg, 828 lines of output
$ npx --yes hyperframes@0.8.144 render -f 30 -q standard -o short_finale_muto.mp4
◆  Rendering hf → short_finale_muto.mp4
   30fps · standard · auto workers (12 cores detected)
   GPU: browser GPU (auto-detect)
  Lint: 0 error(s), 12 warning(s) — run with --lint-verbose for full output.
[WARN] [Compiler] WARNING: Video "s2" has sparse keyframes (max interval: 5.04s). …   (×11 similar)
◇  short_finale_muto.mp4
   141.3 MB · 1m 2.3s video · rendered in 1m 41.3s
$ ffmpeg -loglevel error -y -i short_finale_muto.mp4 …
FATTO short.mp4 62.2s
[corto] ok · … s · 828→12 lines, 60938→1613 chars (-98%) · log: ~/.cache/corto/…_python3.log
```

## Measured

On 6 real logs from one day of video production (HyperFrames renders, Python render pipelines, ffmpeg encode and loudness passes):

| | characters | ≈ tokens |
|---|---:|---:|
| raw output | 166,491 | ~41,600 |
| through `corto` | 4,914 | ~1,200 |

**−98% of command output.** That is the output of those commands, not the total cost of an agent session: your overall saving depends on how much of your session is command output.

## Install

One file, Python 3.9+, no dependencies.

```bash
curl -o ~/.local/bin/corto https://raw.githubusercontent.com/danilopalomba/corto/main/corto.py
chmod +x ~/.local/bin/corto
```

(Or just clone the repo and symlink `corto.py`. Read it first: it's ~150 lines.)

For Claude Code, copy `skills/corto/SKILL.md` to `~/.claude/skills/corto/SKILL.md` so the agent knows when to use it.

## Use

```bash
corto ffmpeg -i in.mp4 -c:v libx264 out.mp4
corto 'cd project && python3 render.py'
corto --lines 80 npx remotion render src/index.ts Main out.mp4
corto --full                 # print the last full log
```

Profiles are picked automatically from the command: ffmpeg/ffprobe, HyperFrames, Remotion, yt-dlp, Python scripts, curl, pip/npm.

## What it never does

- No network, no telemetry, no hooks installed, no config files written.
- It never drops lines that look like errors, warnings or results (English and Italian keywords).
- Full logs stay on your machine in `~/.cache/corto/` (last 200 kept). Delete the folder any time.

## Tests

```bash
python3 -m unittest discover tests
```

---

## In italiano

`corto` lancia un comando, salva tutto l'output in un file e mostra all'agente IA (per esempio Claude Code) solo errori, avvisi e risultati. È pensato per chi fa video: ffmpeg, render HyperFrames/Remotion, yt-dlp, script Python. Sui nostri log veri taglia il 98% dell'output dei comandi (non del consumo totale della sessione). Niente rete, niente telemetria, un solo file.

## License

MIT
