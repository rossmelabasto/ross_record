#!/usr/bin/env python3
"""Does `record` keep the end of what you say when you press Ctrl+C right away?

    python3 test/stop-tail-test.py ./bin/record [other-record ...]

How it works (no real microphone, no noise):
  1. creates a virtual audio output ("rtmic") and makes its monitor the DEFAULT source for the length of the test;
  2. starts `record -n` inside a pseudo-terminal, so Ctrl+C is the real control character (0x03), like on a keyboard;
  3. plays a 5 s 300 Hz tone 2.5 s after the start and sends Ctrl+C at the exact moment the tone ends;
  4. measures the saved file: duration and where silence starts/ends. A complete recording shows the tone ending at ~7.56 s
     followed by the tail of silence; a cut one ends before 7.56 s.
The default source is restored in a `finally` (a first version of this test crashed halfway and left the microphone changed:
see docs/devlog.md). Needs: sox, ffmpeg, paplay, pactl.
"""
import glob
import os
import pty
import select
import subprocess
import sys
import tempfile
import time


def run(ruta, work):
    out = os.path.join(work, os.path.basename(os.path.dirname(os.path.abspath(ruta))) + "-" + str(abs(hash(ruta)) % 1000))
    os.makedirs(out, exist_ok=True)
    pid, fd = pty.fork()
    if pid == 0:
        os.environ["RECORD_DIR"] = out
        os.execv("/bin/bash", ["bash", ruta, "-n", "t"])
    buf = b""

    def leer(seg):
        nonlocal buf
        fin = time.time() + seg
        while time.time() < fin:
            r, _, _ = select.select([fd], [], [], 0.1)
            if r:
                try:
                    buf += os.read(fd, 4096)
                except OSError:
                    return

    leer(2.5)
    pl = subprocess.Popen(["paplay", "--device=rtmic", os.path.join(work, "tone.wav")])
    leer(5.05)
    os.write(fd, b"\x03")
    leer(4.0)
    pl.wait()
    try:
        os.kill(pid, 9)
    except OSError:
        pass
    fs = glob.glob(out + "/*.ogg")
    if not fs:
        return "no file saved"
    dur = float(subprocess.run(["soxi", "-D", fs[0]], capture_output=True, text=True).stdout)
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", fs[0], "-af", "silencedetect=n=-40dB:d=0.15", "-f", "null", "-"], capture_output=True, text=True).stderr
    marcas = [l.split("] ")[1].replace("silence_", "") for l in r.splitlines() if "silence_" in l]
    return f"duration {dur:.2f} s · silences: {' | '.join(marcas)}"


def main(rutas):
    prev = subprocess.run(["pactl", "get-default-source"], capture_output=True, text=True).stdout.strip()
    mod = subprocess.run(["pactl", "load-module", "module-null-sink", "sink_name=rtmic", "sink_properties=device.description=Mic"],
                         capture_output=True, text=True).stdout.strip()
    subprocess.run(["pactl", "set-default-source", "rtmic.monitor"])
    try:
        with tempfile.TemporaryDirectory() as work:
            subprocess.run(["sox", "-n", "-r", "48000", "-c", "1", os.path.join(work, "tone.wav"), "synth", "5", "sine", "300", "vol", "0.5"], check=True)
            print("tone: 5 s, starts at 2.56 s in the file, so it should end at 7.56 s")
            for ruta in rutas:
                print(f"{ruta}: {run(ruta, work)}")
    finally:
        subprocess.run(["pactl", "set-default-source", prev])
        subprocess.run(["pactl", "unload-module", mod])
        print("default source restored:", subprocess.run(["pactl", "get-default-source"], capture_output=True, text=True).stdout.strip())


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1:])
