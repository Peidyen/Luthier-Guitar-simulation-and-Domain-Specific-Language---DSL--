# Luthier
### Physical-Model Stringed Music System

## Overview

**Luthier** is an open-source system for composing and rendering stringed music using **physical modeling** rather than samples, MIDI, or traditional notation.

Music in Luthier is written as text using a domain-specific language called the **Luthier DSL**.
That text acts as “sheet music” describing intent — plucks, slides, mutes, timing, and structure — which is then compiled and rendered into real audio by a physical string simulation engine.

The result sits somewhere between:
- sheet music
- algorithmic composition
- and a playable instrument model

The music lives in text files.
The code exists to make those files audible.

## Naming: Luthier vs. Luthier DSL

This project intentionally distinguishes between the system and the language:

- **Luthier**
  Refers to the overall project: the engine, compiler, renderer, and physical instrument model.

- **Luthier DSL**
  Refers specifically to the domain-specific language used to write musical scores for Luthier.

The name *Luthier* comes from the craftsperson who builds stringed instruments.
It reflects the project’s focus on resonance, tension, decay, and expressive physical behavior — not sample playback or MIDI abstraction.

## Why This Exists

Most music tools separate composition from sound.
Luthier deliberately does not.

Here:
- the score *is* the code
- timing is explicit
- physical behavior matters
- structure is intentional rather than implicit

Luthier was created to explore a different way of composing:
- writing music as structured text
- thinking in gestures instead of grids
- letting physical models shape expression
- treating composition as a designed system

On a personal level, this project also began as a message to family — a way of showing that engineering, creativity, and emotion can coexist in the same artifact.

## What the Luthier DSL Looks Like

Music is written as plain text instructions using the **Luthier DSL**:

    @tempo 68

    pluck s=6 f=2 vel=0.75
    wait 4

    pluck s=3 f=1 vel=0.6
    slide s=3 to=2 dur=1.5
    wait 6

    mute s=all amt=0.5

Conceptually:
- `pluck` excites a physical string
- `slide` changes pitch over time without re-plucking
- `wait` advances musical time
- `mute` damps string energy
- structure emerges from sequencing

There is no piano roll, no MIDI grid, and no notation parser.
The text itself is the score, written in the Luthier DSL.

## Project Structure

A typical layout looks like this:

    dsl/
      ronco_concerto_fsharp_minor.dsl

    renderer/
      parser.py
      compiler.py
      karplus_strong.py
      render_wav.py

    export/
      export_mp3.py

    out/
      out.wav
      out.mp3

    README.md

Exact filenames may evolve, but the architecture is stable.

## How Rendering Works

The pipeline is intentionally simple and explicit:

    Luthier DSL (text)
      → abstract syntax tree
        → timed string events
          → physical string simulation
            → WAV (lossless)
              → MP3 (optional)

WAV is the authoritative output.
Compressed formats are build artifacts.

Rendering is offline and deterministic.

## Requirements

Required:
- Python 3.9 or newer
- Python standard library

Optional (for MP3 export):
- ffmpeg

On Windows:

    winget install ffmpeg

Verify:

    ffmpeg -version

## Running an Example

Render a DSL file to WAV:

    python render_wav.py dsl/ronco_concerto_fsharp_minor.dsl out.wav

Convert to MP3:

    ffmpeg -y -i out.wav -codec:a libmp3lame -b:a 192k out.mp3

## Philosophy

Luthier intentionally avoids:
- MIDI abstractions
- real-time performance constraints
- GUI-first workflows

Instead, it embraces:
- composition as text
- physical modeling over samples
- time as an explicit dimension

It is not meant to replace traditional tools.
It is meant to create a new space between code and music.

## Status

This is an early but functional system.

The Luthier DSL, compiler, and renderer are stable enough for experimentation, composition, sharing, and extension.

## License

Open source.

A permissive license such as **MIT** or **Apache-2.0** is recommended.

## A Note

This repository exists because someone wanted to write music differently and understand sound deeply.

*This is how I think, and this is what I love.*
