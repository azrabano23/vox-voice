# VOX-1

A handheld voice changer that cancels its own feedback.

Talk into it, and a changed voice comes out of the speaker, live. When you press play, it hisses for a second, learns the echo path from its speaker to its mic, and subtracts that echo before running any effect. That's why it doesn't squeal.

![Board](docs/photos/board-speaker-mic.jpg)

## How it works

```mermaid
flowchart LR
  mic[Electret mic] --> pre[MCP6002 preamp x11]
  pre --> lpf[RC low-pass 3.4 kHz]
  lpf --> adc[RP2040 ADC 16 kHz]
  adc --> dsp[Echo cancel + effect]
  dsp --> pwm[PWM + RC filter]
  pwm --> amp[PAM8403]
  amp --> spk[Speaker]
  spk -. echo .-> mic
```

| | |
|---|---|
| Core | RP2040, 125 MHz, fixed-point DSP |
| Audio | 12-bit, 16 kHz, 64-sample blocks (4 ms) |
| Feedback | 256-tap learned echo canceller |
| Effects | Deep, Chipmunk, Tremolo, Robot, Echo |
| Power | USB-C, eFuse, 5 V and 3.3 V rails |
| Board | 2-layer, KiCad 9, assembled by JLCPCB |

## Repo

- `hardware/`: KiCad project, Gerbers, BOM and CPL, schematic PDF, renders, and ERC/DRC reports (both 0 errors)
- `firmware/`: our port and the new effects (see [firmware/README.md](firmware/README.md))
- `prototype/`: the first Python and browser versions of the effects
- `site/`: project page

## Team

Azra Bano (firmware), Ranbir Shanker (schematic), Gargi Bansu (layout), Michelle Newton (power and simulation), Melanie Molina (integration and test).

Built for Rutgers Principles of EE II, Fall 2026. Our design was one of three in the class chosen for fabrication. The base firmware and echo canceller come from Prof. Minning Zhu.
