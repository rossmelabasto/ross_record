# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [0.2.0] - 2026-12-04

### Fixed

- The last second or two of every recording was lost when you pressed Ctrl+C. SoX's PulseAudio capture ran almost 2 s behind real time and closed the file with that audio still in its buffer. Capture latency is now 50 ms (`RECORD_LATENCY`, in ms), so what you said is what gets saved.

### Added

- Ctrl+C no longer cuts instantly: it keeps recording 1 s more (`-T SEC` or `RECORD_TAIL`, `0` = stop right away) and shows it, so the end of the last word is never lost. A second Ctrl+C stops at once.
- A clear `REC` banner appears the moment the microphone is really capturing ("speak now"), instead of leaving you guessing during the start-up, and a `stopping` line while the tail is recorded.

## [0.1.0] - 2026-11-25

### Added

- `record` as its own project (it used to ship inside ross_transcribe 0.2.0): record from the microphone with a live level meter, then transcribe, save a `.txt` or nothing.
- `-s` hands-free mode, `-c` clean-up, `-d` maximum length, `-f` format, `-i`/`-l` sources, `-L` transcript language, `-t`/`-o`/`-n`.
- `-V` shows the version.
- Signed packages `ross-record` for pacman, APT and DNF on repo.rossmel.com.
