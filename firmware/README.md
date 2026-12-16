# Firmware

Our board runs Prof. Minning Zhu's reference firmware (`FixedStep3`, revision run-mode-three-5), ported to our pin map. His source isn't included in this repo because it's his to share. This folder has only our changes.

| File | What it is |
|---|---|
| `src/board_pins.h` | Our pin map |
| `team-port.patch` | Every change we made to his source: the button pins, plus the Robot and Echo effects |
| `tests/test_team_effects.cpp` | Known-answer tests for the new effects |

## What changed

| | His board | Our board (PEE2 Rev 1) |
|---|---|---|
| Mic | GP26 / ADC0 | same |
| PWM audio | GP15 | same |
| Effect button | GP0 | GP13 (SW3) |
| Play / stop | GP11 | GP14 (SW4) |
| Amp mute | GP22 | none, PAM8403 SHDN and MUTE are tied to 5 V |
| Speaker | 4 ohm | 8 ohm |

New effects:

- **Robot:** ring modulation, `y = x * sin(2*pi*50*t)`, using a 65-entry quarter-wave sine table stored in flash.
- **Echo:** `y[n] = x[n] + 0.4 * y[n-1800]`. That's a 112.5 ms delay, and each repeat is 8 dB quieter than the last.
- **Zero extra RAM:** both reuse the existing 2048-sample buffer. The build keeps 25,608 bytes of SRAM headroom, the same as the original.

Effect order on SW3: Deep, Chipmunk, Tremolo, Robot, Echo.

## Build

1. Copy his `FixedStep3/` folder and `tests/` folder in here.
2. Run `patch -p1 < team-port.patch`, then copy `src/board_pins.h` into `FixedStep3/`.
3. Compile with arduino-pico 4.5.4, board `rp2040:rp2040:generic`, 16 MB flash, 125 MHz, Optimize2.

## Flash and run

1. Hold BOOTSEL, tap RUN, then let go of BOOTSEL. Drag the `.uf2` onto the `RPI-RP2` drive that appears.
2. Keep the board on USB to a laptop that stays awake.
3. Press SW4 and stay quiet for about 1.5 s. The board plays a test hiss, learns the echo from its speaker to its mic, and then goes live.

## Bring-up checks

| Test point | Expect |
|---|---|
| TP7 (VBUS) | about 5 V |
| TP6 (after eFuse) | about 5 V |
| TP3 | 3.3 V |
| TP4 (RP2040 core) | about 1.1 V |
| TP8 (bias midpoint) | about 1.65 V |
| TP1 (ADC in, idle) | about 1.65 V |

For debugging, open a serial monitor at 115200 baud and type `status`.

## Known issue

There's no amp mute line, so expect a small click when audio starts and stops. The fix for Rev 2 is to route PAM8403 SHDN to a GPIO.
