#pragma once
// Pin map for OUR board: "VOICE CHANGER / PEE2 / REV 1" (team of Azra, Ranbir,
// Gargi, Michelle, Melanie). Taken from VoiceChangerFinal.kicad_sch and
// Ranbir_Schematic_Handoff.pdf.
//
//   MIC_ADC   GP26 / ADC0  (U4 pad 38)  same as Prof. Zhu's board
//   PWM_AUDIO GP15         (U4 pad 18)  same as Prof. Zhu's board
//   SW3       GP13  active low, 10k external pull-up  -> EFFECT (was GP0 "Record")
//   SW4       GP14  active low, 10k external pull-up  -> PLAY/STOP (was GP11 "Play")
//
// Our PAM8403 has ~SHDN and ~MUTE tied to +5 V, so the amplifier is always on.
// Prof. Zhu's GP22 amp-enable line does not exist on our board; the firmware
// still drives GP22 (an unconnected pin), which is harmless. Without a mute
// line, expect a small click when audio starts and stops.
namespace board {
constexpr unsigned PIN_EFFECT = 13;
constexpr unsigned PIN_PLAY = 14;
}
