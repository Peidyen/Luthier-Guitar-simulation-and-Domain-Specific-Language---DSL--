"""Step 4 (Enhanced): Offline render (WAV) with

1) Same-sample dispatch ordering (mute wins)
2) `strum` as compiler sugar (expands into timed plucks)
3) `slide` as a time-based pitch modulator (offline-safe)

Usage:
    python render_wav.py input.dsl out.wav

Or run without args to render the built-in demo.

Notes:
- This is still a minimal prototype. The slide implementation is intentionally pragmatic.
- Next iteration would replace the retune/resample slide with a proper fractional-delay model.
"""

from __future__ import annotations

import sys
import wave
import math
import random
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Tuple
import re

# -----------------
# Step 3: DSL → AST → Events
# -----------------

@dataclass
class Statement:
    pass

@dataclass
class Directive(Statement):
    name: str
    params: Dict[str, Any]

@dataclass
class Wait(Statement):
    duration: str

@dataclass
class Action(Statement):
    verb: str
    args: List[str]          # positional args like chord symbol, direction
    params: Dict[str, Any]   # key=value params

@dataclass
class GuitarEvent:
    time: float
    string: Optional[int]    # 1..6 or None for "all"/unspecified
    action: str
    params: Dict[str, Any]

DURATION_RE = re.compile(r"^([0-9]+)/([0-9]+)$")


def parse_duration(token: str, tempo: float) -> float:
    token = token.strip().lower()

    # Explicit seconds
    if token.endswith("s"):
        return float(token[:-1])

    # Explicit milliseconds
    if token.endswith("ms"):
        return float(token[:-2]) / 1000.0

    # Fractional note (1/4, 1/8, etc.)
    m = DURATION_RE.match(token)
    if m:
        num, den = map(int, m.groups())
        beats = (num / den) * 4.0
        return (60.0 / tempo) * beats

    # Otherwise: beats
    beats = float(token)
    return (60.0 / tempo) * beats


def parse_line(line: str) -> Optional[Statement]:
    line = line.strip()
    if not line or line.startswith("#"):
        return None

    if line.startswith("@"):  # directive
        parts = line[1:].split()
        name = parts[0]
        params: Dict[str, Any] = {}
        for p in parts[1:]:
            if "=" in p:
                k, v = p.split("=", 1)
                params[k] = v
            else:
                params.setdefault("value", p)
        return Directive(name, params)

    if line.startswith("wait"):
        _, dur = line.split(maxsplit=1)
        return Wait(duration=dur)

    parts = line.split()
    verb = parts[0]
    args: List[str] = []
    params: Dict[str, Any] = {}
    for tok in parts[1:]:
        if "=" in tok:
            k, v = tok.split("=", 1)
            params[k] = v
        else:
            args.append(tok)
    return Action(verb, args=args, params=params)


def parse_program(source: str) -> List[Statement]:
    ast: List[Statement] = []
    for line in source.splitlines():
        stmt = parse_line(line)
        if stmt:
            ast.append(stmt)
    return ast


@dataclass
class CompileContext:
    tempo: float = 120.0
    time: float = 0.0


# -----------------
# Chord → voicing (minimal)
# -----------------

NOTE_TO_SEMI = {
    "C": 0, "C#": 1, "Db": 1,
    "D": 2, "D#": 3, "Eb": 3,
    "E": 4,
    "F": 5, "F#": 6, "Gb": 6,
    "G": 7, "G#": 8, "Ab": 8,
    "A": 9, "A#": 10, "Bb": 10,
    "B": 11,
}

QUALITY_INTERVALS = {
    "": [0, 4, 7],
    "m": [0, 3, 7],
    "min": [0, 3, 7],
    "7": [0, 4, 7, 10],
    "maj7": [0, 4, 7, 11],
    "m7": [0, 3, 7, 10],
    "dim": [0, 3, 6],
    "aug": [0, 4, 8],
    "sus2": [0, 2, 7],
    "sus4": [0, 5, 7],
}

# Open-position shapes in standard tuning (6→1). -1 means don't play.
OPEN_SHAPES: Dict[str, List[int]] = {
    "E":  [0, 2, 2, 1, 0, 0],
    "Em": [0, 2, 2, 0, 0, 0],
    "A":  [-1, 0, 2, 2, 2, 0],
    "Am": [-1, 0, 2, 2, 1, 0],
    "D":  [-1, -1, 0, 2, 3, 2],
    "Dm": [-1, -1, 0, 2, 3, 1],
    "G":  [3, 2, 0, 0, 0, 3],
    "C":  [-1, 3, 2, 0, 1, 0],
    "F":  [-1, -1, 3, 2, 1, 1],
}


def parse_chord_symbol(sym: str) -> Tuple[int, List[int]]:
    if not sym:
        raise ValueError("Empty chord symbol")

    root = sym[0].upper()
    rest = sym[1:]
    if rest.startswith(("#", "b")):
        root += rest[0]
        rest = rest[1:]

    quality = (rest or "").replace("-", "m")

    if root not in NOTE_TO_SEMI:
        raise ValueError(f"Unknown chord root: {root}")

    if quality in QUALITY_INTERVALS:
        intervals = QUALITY_INTERVALS[quality]
    elif quality.startswith("m"):
        intervals = QUALITY_INTERVALS["m"]
    else:
        intervals = QUALITY_INTERVALS[""]

    return NOTE_TO_SEMI[root], intervals


def chord_to_voicing(sym: str) -> List[Tuple[int, int]]:
    """Return a list of (string, fret).

    Step 4 strategy:
    - Prefer known open shapes.
    - Otherwise generate a simple 4-note voicing on strings 5..2.
    """
    if sym in OPEN_SHAPES:
        frets_6_to_1 = OPEN_SHAPES[sym]
        out: List[Tuple[int, int]] = []
        for i, fret in enumerate(frets_6_to_1):
            if fret >= 0:
                string = 6 - i
                out.append((string, fret))
        return out

    root_semi, intervals = parse_chord_symbol(sym)
    chord_tones = [(root_semi + iv) % 12 for iv in intervals]

    # open-string semitones 6..1: E A D G B E
    open_semi_6_to_1 = [4, 9, 2, 7, 11, 4]

    out: List[Tuple[int, int]] = []
    for idx, s in enumerate([5, 4, 3, 2]):
        open_semi = open_semi_6_to_1[6 - s]
        target = chord_tones[idx % len(chord_tones)]

        best_fret = 0
        best_cost = 1e9
        for fret in range(0, 8):
            if (open_semi + fret) % 12 == target:
                if fret < best_cost:
                    best_cost = fret
                    best_fret = fret

        out.append((s, best_fret))

    return out


# -----------------
# Compiler: adds strum sugar + deterministic ordering
# -----------------

ACTION_PRIORITY = {
    # lower runs earlier; higher runs later (mute wins by running last)
    "pluck": 10,
    "slide": 20,
    "bend": 20,
    "harmonic": 20,
    "hammer": 20,
    "pull": 20,
    "mute": 30,
}


def compile_ast(ast: List[Statement]) -> List[GuitarEvent]:
    ctx = CompileContext()
    events: List[GuitarEvent] = []

    for stmt in ast:
        if isinstance(stmt, Directive):
            if stmt.name == "tempo":
                v = stmt.params.get("value") or next(iter(stmt.params.values()))
                ctx.tempo = float(v)

        elif isinstance(stmt, Wait):
            ctx.time += parse_duration(stmt.duration, ctx.tempo)

        elif isinstance(stmt, Action):
            if stmt.verb == "strum":
                if not stmt.args:
                    raise ValueError("strum requires chord symbol, e.g. 'strum Em down'")

                chord = stmt.args[0]
                direction = stmt.args[1] if len(stmt.args) > 1 else "down"
                vel = float(stmt.params.get("vel", 0.8))
                spread = float(stmt.params.get("spread", 0.03))

                voicing = chord_to_voicing(chord)  # (string, fret)
                ordered = sorted(voicing, key=lambda x: x[0], reverse=(direction == "down"))

                for i, (s, f) in enumerate(ordered):
                    t = ctx.time + i * spread
                    events.append(
                        GuitarEvent(
                            time=t,
                            string=s,
                            action="pluck",
                            params={"s": str(s), "f": str(f), "vel": str(vel), "_src": "strum", "chord": chord},
                        )
                    )

            else:
                s = stmt.params.get("s")
                if s is None:
                    string: Optional[int] = None
                elif s == "all":
                    string = None
                else:
                    string = int(s)

                events.append(GuitarEvent(time=ctx.time, string=string, action=stmt.verb, params=stmt.params))

    # Deterministic ordering for identical timestamps
    events.sort(key=lambda e: (e.time, ACTION_PRIORITY.get(e.action, 20), e.action))
    return events


# -----------------
# Backend: Karplus–Strong string with slide modulation
# -----------------


def freq_for_string_fret(open_hz: float, fret: int) -> float:
    return open_hz * (2.0 ** (fret / 12.0))


class KarplusStrongString:
    """Karplus–Strong string with an offline-safe slide.

    Slide approach (pragmatic):
    - While sliding, we linearly interpolate target frequency.
    - When the implied delay length changes, we resample the ring buffer to the new length.

    This produces a recognizable pitch glide and keeps the prototype simple.
    """

    def __init__(self, sample_rate: int):
        self.sr = sample_rate
        self.buffer: List[float] = [0.0]
        self.idx = 0
        self.decay = 0.996
        self.active = False
        self.damping = 0.0

        # pitch/slide state
        self.current_freq = 110.0
        self.slide_active = False
        self.slide_start_freq = 110.0
        self.slide_target_freq = 110.0
        self.slide_total = 0
        self.slide_left = 0

    def pluck(self, freq_hz: float, velocity: float = 0.8):
        self.current_freq = float(freq_hz)
        n = max(2, int(self.sr / max(20.0, self.current_freq)))
        amp = max(0.0, min(float(velocity), 1.0))
        self.buffer = [(random.random() * 2.0 - 1.0) * amp for _ in range(n)]
        self.idx = 0
        self.active = True
        self.damping = min(self.damping, 0.2)

        self.slide_active = False
        self.slide_left = 0

    def mute(self, amount: float = 1.0):
        self.damping = max(0.0, min(float(amount), 1.0))

    def slide(self, target_freq: float, duration_seconds: float):
        if not self.active:
            return
        self.slide_active = True
        self.slide_start_freq = self.current_freq
        self.slide_target_freq = float(target_freq)
        self.slide_total = max(1, int(duration_seconds * self.sr))
        self.slide_left = self.slide_total

    def _resample_buffer_to_length(self, n: int):
        old = self.buffer
        m = len(old)
        if n == m:
            return
        if m <= 2:
            self.buffer = [0.0] * n
            self.idx = 0
            return

        new_buf = [0.0] * n
        for i in range(n):
            pos = (i * (m - 1)) / max(1, (n - 1))
            j = int(pos)
            frac = pos - j
            a = old[j]
            b = old[min(j + 1, m - 1)]
            new_buf[i] = (1.0 - frac) * a + frac * b

        self.idx = int((self.idx / max(1, m)) * n) % n
        self.buffer = new_buf

    def _apply_slide(self):
        if not self.slide_active or self.slide_left <= 0:
            self.slide_active = False
            return

        progressed = (self.slide_total - self.slide_left) / self.slide_total
        freq = (1.0 - progressed) * self.slide_start_freq + progressed * self.slide_target_freq

        desired_n = max(2, int(self.sr / max(20.0, freq)))
        if desired_n != len(self.buffer):
            self._resample_buffer_to_length(desired_n)

        self.current_freq = freq
        self.slide_left -= 1
        if self.slide_left <= 0:
            self.current_freq = self.slide_target_freq
            desired_n = max(2, int(self.sr / max(20.0, self.current_freq)))
            self._resample_buffer_to_length(desired_n)
            self.slide_active = False

    def process(self) -> float:
        if not self.active or not self.buffer:
            return 0.0

        self._apply_slide()

        a = self.buffer[self.idx]
        b = self.buffer[(self.idx + 1) % len(self.buffer)]
        y = 0.5 * (a + b)

        y *= self.decay * (1.0 - self.damping)

        self.buffer[self.idx] = y
        self.idx = (self.idx + 1) % len(self.buffer)

        if abs(y) < 1e-5:
            if sum(abs(x) for x in self.buffer[: min(32, len(self.buffer))]) < 32 * 1e-5:
                self.active = False
                return 0.0

        return y


# -----------------
# Offline renderer with same-sample ordering
# -----------------

@dataclass
class RenderConfig:
    sample_rate: int = 44100
    seconds_tail: float = 1.5
    master_gain: float = 0.9


class OfflineGuitarRenderer:
    def __init__(self, config: RenderConfig = RenderConfig()):
        self.cfg = config
        self.strings = [KarplusStrongString(self.cfg.sample_rate) for _ in range(6)]
        self.open_hz_6_to_1 = [82.406889, 110.0, 146.832384, 195.997718, 246.941651, 329.627557]

    def _string_index(self, s: int) -> int:
        if not (1 <= s <= 6):
            raise ValueError(f"Invalid string: {s} (expected 1..6)")
        return s - 1

    def _open_hz(self, s: int) -> float:
        return self.open_hz_6_to_1[6 - s]

    def render(self, events: List[GuitarEvent]) -> List[float]:
        sr = self.cfg.sample_rate
        end_time = (events[-1].time if events else 0.0) + self.cfg.seconds_tail
        total_samples = int(math.ceil(end_time * sr))

        # Group events by sample so we can apply deterministic ordering inside the sample.
        buckets: Dict[int, List[GuitarEvent]] = {}
        for e in events:
            si = int(round(e.time * sr))
            buckets.setdefault(si, []).append(e)

        out = [0.0] * total_samples

        for i in range(total_samples):
            if i in buckets:
                # Order within the same sample: pluck/modulation first, mute last.
                for e in sorted(buckets[i], key=lambda ev: ACTION_PRIORITY.get(ev.action, 20)):
                    self._dispatch(e)

            sample = 0.0
            for voice in self.strings:
                sample += voice.process()

            sample *= self.cfg.master_gain
            out[i] = max(-1.0, min(1.0, sample))

        return out

    def _dispatch(self, e: GuitarEvent) -> None:
        if e.action == "pluck":
            if e.string is None:
                raise ValueError("pluck requires s=<1..6>")
            s = int(e.params["s"])
            f = int(e.params.get("f", 0))
            vel = float(e.params.get("vel", 0.8))
            freq = freq_for_string_fret(self._open_hz(s), f)
            self.strings[self._string_index(s)].pluck(freq_hz=freq, velocity=vel)

        elif e.action == "slide":
            if e.string is None:
                raise ValueError("slide requires s=<1..6>")
            s = int(e.params["s"])
            to_f = int(e.params.get("to", e.params.get("f", 0)))
            dur = float(e.params.get("dur", 0.25))
            target = freq_for_string_fret(self._open_hz(s), to_f)
            self.strings[self._string_index(s)].slide(target_freq=target, duration_seconds=dur)

        elif e.action == "mute":
            amt = float(e.params.get("amt", 1.0))
            s = e.params.get("s", "all")
            if s == "all" or e.string is None:
                for voice in self.strings:
                    voice.mute(amount=amt)
            else:
                self.strings[self._string_index(int(s))].mute(amount=amt)

        else:
            # Ignored in this step
            return


def write_wav(path: str, samples: List[float], sample_rate: int) -> None:
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)

        frames = bytearray()
        for x in samples:
            x = max(-1.0, min(1.0, float(x)))
            i16 = int(round(x * 32767.0))
            frames += int(i16).to_bytes(2, byteorder="little", signed=True)
        wf.writeframes(frames)


def read_text_file(path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


# If no DSL file is provided, we load demo.dsl from disk.
# This keeps the code stable and lets you iterate musically without editing Python.
DEMO_DSL_PATH = "demo.dsl"


def main(argv: List[str]) -> int:
    if len(argv) == 3:
        dsl_path, out_path = argv[1], argv[2]
        source = read_text_file(dsl_path)
    else:
        out_path = "out.wav"
        try:
            source = read_text_file(DEMO_DSL_PATH)
        except FileNotFoundError:
            raise FileNotFoundError(
                f"No DSL file provided and '{DEMO_DSL_PATH}' was not found. "
                "Create a demo.dsl file or pass a DSL file explicitly."
            )

    ast = parse_program(source)
    events = compile_ast(ast)

    renderer = OfflineGuitarRenderer(RenderConfig(sample_rate=44100))
    audio = renderer.render(events)
    write_wav(out_path, audio, renderer.cfg.sample_rate)

    print(f"Rendered {len(audio)} samples to {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
