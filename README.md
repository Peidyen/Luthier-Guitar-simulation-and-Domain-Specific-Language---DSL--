# Synthetic String DSL  
### Domain-Specific Language for Physical-Model Stringed Music

## Overview

This project is an open-source **Domain-Specific Language (DSL)** and rendering engine for composing and synthesizing **stringed instrument music** using physical modeling.

Instead of traditional notation, MIDI, or DAW timelines, music is written as plain-text “sheet music” that describes musical intent: plucks, slides, mutes, timing, and structure. That text is then compiled and rendered into real audio using a physical string simulation.

The result sits somewhere between sheet music, algorithmic composition, and a playable instrument model.

This repository includes:
- A DSL for describing stringed music
- A compiler that converts DSL into timed events
- A physical string synthesis engine
- Offline WAV rendering
- Optional MP3 export
- Example compositions, including an electronic klezmer–inspired piece

The music itself lives in the DSL files. The code exists to make those files audible.

## Why This Exists

Most music tools separate composition from sound.  
This project deliberately does not.

Here, the score *is* the code. Timing is explicit. Physical behavior matters. Musical structure is intentional rather than implicit.

This DSL was created to explore a different way of composing:
- writing music as structured text
- thinking in gestures instead of grids
- letting physical models shape expression
- treating composition as a designed system

On a personal level, this project also began as a message to family — a way of showing that engineering, creativity, and emotion can coexist in the same artifact. That origin is not hidden, because it is part of the point.

## What the DSL Looks Like

Music is written as plain text instructions. For example:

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
The text itself is the score.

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

Exact filenames may change, but the architecture is stable.

## How Rendering Works

The pipeline is intentionally simple and explicit:

    DSL text
      → abstract syntax tree
        → timed string events
          → physical string simulation
            → WAV (lossless)
              → MP3 (optional)

WAV is the authoritative output.  
Compressed formats are build artifacts.

Rendering is offline and deterministic, making the system reproducible and suitable for long-form compositions.

## Requirements

**Required**
- Python 3.9 or newer
- Python standard library (for WAV rendering)

**Optional (for MP3 export)**
- ffmpeg

On Windows, ffmpeg can be installed with:

    winget install ffmpeg

Verify installation with:

    ffmpeg -version

## Running an Example

Render a DSL file to WAV:

    python render_wav.py dsl/ronco_concerto_fsharp_minor.dsl out.wav

Convert the WAV file to MP3:

    ffmpeg -y -i out.wav -codec:a libmp3lame -b:a 192k out.mp3

## Philosophy

This project intentionally avoids:
- MIDI abstractions
- real-time performance constraints
- GUI-first workflows
- hidden timing behavior

Instead, it embraces:
- composition as text
- physical modeling over samples
- time as an explicit dimension
- music as a designed system

It is not meant to replace traditional tools.  
It is meant to create a new space between code and music.

## Status

This is an early but functional system.

The DSL, compiler, and renderer are stable enough for:
- experimentation
- composition
- sharing
- extension

Future directions may include:
- additional articulations
- expressive timing curves
- multiple instrument types
- alternate physical models
- formal grammar documentation

## License

Open source.

Intended for learning, experimentation, composition, and reuse.  
A permissive license such as **MIT** or **Apache-2.0** is recommended.

## A Note

This repository exists because someone wanted to write music differently, understand sound deeply, and leave behind an artifact that says:

*This is how I think, and this is what I love.*

If that resonates with you, welcome.
