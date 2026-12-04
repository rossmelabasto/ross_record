# ross_record devlog

A living log of every improvement to `record`: what was wrong, how it was found, what changed and what it taught. It is the raw material for blog posts and short videos, so each entry keeps the evidence (numbers, commands, mistakes). Add a new entry for every change worth explaining, newest first.

Entry template: **date and version · symptom · how it was found · cause · fix · evidence · lessons · ideas for posts.**

---

## 2026-12-04 · v0.2.0 · "Why does my recording lose the last second?"

### Symptom
Recording voice-overs for a video (six short takes, one `record -c -n tN` each), the last words of most takes were missing. Pressing Ctrl+C right after saying the last word saved a file that ended mid-sentence ("...you can make your", "...run npm", "...it's so"). The takes where the speaker waited a moment before Ctrl+C came out complete. The speaker also felt the recorder "takes a moment to start", so he talked as soon as he pressed Enter.

### How it was found
- First guess: user error. The takes that were cut ended in voice, the complete ones ended in silence. That looked like "press Ctrl+C later", but the user was already pausing, so something else was going on.
- Each take was transcribed and the level of the last 0.1 s measured in steps. A cut word shows loud audio up to the very last sample (-17 dB), a finished sentence decays to silence (-31, -55, -68 dB).
- Two ideas were ruled out by reading the code: `-c` (highpass 80 and `norm -1` do not trim) and the Ogg encoder flush.
- The reproduction below showed the real cause: SoX was almost two seconds behind real time.

### Reproduction without a microphone
`test/stop-tail-test.py`: a virtual audio output (`module-null-sink`) becomes the default source, `record` runs inside a pseudo-terminal so Ctrl+C is the real `0x03` character, a 5 s 300 Hz tone plays starting at 2.5 s, and Ctrl+C is sent at the exact moment the tone ends. The saved file tells everything: the tone should end at 7.56 s.

| version | file length | tone ends at | what was lost |
|---|---|---|---|
| 0.1.0 | 5.80 s | 5.80 s (cut) | 1.76 s of the tone |
| tail of 1.5 s only | 7.17 s | 7.17 s (cut) | 0.39 s |
| tail 1.5 s + 50 ms latency | 9.05 s | 7.56 s | nothing, plus 1.49 s of silence |
| 0.2.0 final (tail 1 s) | 8.53 s | 7.56 s | nothing, plus 0.97 s of silence |

### Cause
`sox -t pulseaudio` asks PulseAudio/PipeWire for its default, generous capture latency. Audio reaches SoX about 1.8 s late. When Ctrl+C arrives SoX closes the file at once, and whatever was still in flight (the last ~1.8 s) is dropped. The longer the habit of speaking right up to Ctrl+C, the more of the end disappears. The symptom showed up at the end of the file, but the cause sat at the beginning of the pipeline.

### Fix
1. **Capture latency**: `PULSE_LATENCY_MSEC=50` for the `sox` process (`RECORD_LATENCY` to change it). This is the real fix: the file now holds what was said.
2. **A tail after Ctrl+C**: the first Ctrl+C no longer reaches SoX. SoX runs under `setsid` (its own session), so the terminal's `SIGINT` only reaches the script; a handler keeps recording for 1 s (`-T SEC`, `RECORD_TAIL`, `0` = stop at once) and then sends `SIGINT` to SoX itself. A second Ctrl+C stops immediately. It is a safety margin, and it also leaves a clean second of silence at the end, which helps forced-alignment tools.
3. **Honest feedback**: a red `● REC speak now` line appears when the first meter reading arrives, meaning the microphone is really capturing; until then it says `starting the microphone`. During the tail it shows `■ stopping · still recording 1 s...`.
4. **Plumbing**: the meter (`perl`) is read from a FIFO instead of a pipe so the script has SoX's real PID to signal, and it waits for the meter to finish printing before continuing.

### Mistakes worth telling
- The first version of the test crashed halfway and **left the default microphone pointing at the virtual one**. The test now restores it in a `finally`. Lesson: a test that touches system state needs cleanup that cannot be skipped.
- The old code had a comment "a handler, not `trap '' INT`: an ignored signal is inherited and SoX wouldn't stop". That is still true and is why SoX gets its own session instead of ignoring the signal.
- First measurement: `transcribe -q` printed no text at all, which looked like "silent audio" for a few minutes. Without `-q` the text is there. Check the tool before blaming the data.

### Lessons
- Measure before blaming the user: the end of the file looked like a user habit but was a buffer.
- Make the bug reproducible with a fake device and a known signal (a tone with a known end), so the result is a number and not a feeling.
- When a tool seems "slow to start" or "cuts the end", look at buffering and latency on both ends of the pipeline.
- UI that says what is happening ("REC now", "stopping") removes a whole class of user mistakes.

### Ideas for posts
- **HOW IT WORKS**: "Why did my recording lose the last second?" A conveyor belt that runs two seconds behind; the file is closed while the last boxes are still on the belt.
- **FUN FACT**: "Your computer hears you almost 2 seconds late (if the program asks politely)".
- **TOOL**: ross_record 0.2.0: now it keeps what you said, and tells you when it is really recording.
- **BLOG** (EN/ES): the whole story above, with the table, the fake microphone trick and the leaked-microphone mistake. Suggested images: terminal with the `● REC` banner, before/after waveform of the tone, the one-line diagram `mic → PipeWire (buffer 1.8 s) → SoX → file`.

### Ideas for later versions
- An interview mode (`record --prompts file.txt`) that shows one question at a time and records the answer: useful to collect voice samples.
- A visible countdown while the tail is recorded.
- A warning when the level is too low or clipping.
- Reading the real latency of the source instead of a fixed 50 ms.
