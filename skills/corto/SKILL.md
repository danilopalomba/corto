---
name: corto
description: Run long media commands (ffmpeg, HyperFrames/Remotion renders, yt-dlp, Python pipeline scripts, uploads) through `corto` so only errors, warnings and results reach the context. Use before any command whose output can be hundreds of lines.
---

# corto: keep long command output out of the context

`corto <command>` runs the command, saves the full output to `~/.cache/corto/`, and prints only errors, warnings (similar ones grouped), results and the last lines. The exit code is preserved.

- Use it for: `ffmpeg` encodes and filters, `npx hyperframes render`, `npx remotion render`, `yt-dlp`, `pip/npm install`, your own build/render/upload scripts.
- Quote compound commands: `corto 'cd project && python3 render.py'`.
- Need more lines: `corto --lines 80 <command>`. Need everything to debug: `corto --full` (last log) or `corto --full <log path>`.
- Don't use it for commands that are already short (`ls | head`, `ffprobe -of csv`) or for background jobs (write to a log file and read `tail` instead).
- It is a filter, not a fixer: if the summary shows an error you don't understand, read the full log before guessing.
