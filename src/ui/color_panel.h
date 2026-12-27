#pragma once
#include "parameter_panel.h"
#include "hex_visual.h"

namespace mesoshatter {
// 240 x 240 layout shared by Rack's vector renderer and the RGB565 TFT.
// Integer formatting also works with newlib-nano without printf-float.
template <class Canvas>
void DrawColorPanel(Canvas& d, const PanelState& panel, bool ring = false) {
    constexpr uint32_t dark = 0x040f18, ink = 0xecf8ff;
    constexpr uint32_t mint = 0x5ff2cc, orange = 0xff8d63, grid = 0x1a3742;
    d.Rect(0, 0, 240, 240, dark);
    if (panel.gesture.ticks) {
        hexview::Draw(d, panel);
        d.Label(18, 9, panel.both ? "BOTH" : panel.selected_channel ? "R" : "L", 12, ink);
        if (ring) d.Label(226, 10, "RM", 12, orange);
        return;
    }
    static const char* const titles[] = {"VOICE", "TONE", "MOD"};
    static const char* const notes[] = {"C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"};
    const int note = 48 + int(std::round(panel.pitch));
    char line[48];
    std::snprintf(line, sizeof(line), "%s%d", notes[note % 12], note / 12);
    if (panel.both) {
        d.Rect(6, 7, 62, 26, mint);
        d.Label(37, 21, "BOTH", 22, dark);
    } else {
        d.Rect(6 + 32 * panel.selected_channel, 7, 30, 26, mint);
        d.Label(21, 21, "L", 22, panel.selected_channel ? ink : dark);
        d.Label(53, 21, "R", 22, panel.selected_channel ? dark : ink);
    }
    d.Label(121, 21, titles[panel.page], 22, ink);
    d.Label(207, 21, line, 22, mint);
    if (ring) d.Label(171, 21, "RM", 12, orange);
    else if (panel.gate) d.Rect(166, 16, 8, 8, orange);
    d.Rect(8, 40, 224, 2, grid);
    d.Rect(8, 39, 224 * panel.envelope, 4, panel.gate ? mint : orange);
    auto* v = panel.controls;
    static const char* const tags[][8] = {
        {"ATK","DEC","SUS","REL","CHA","SHP","FLD","ANI"},
        {"INT","GRV","SB1","SB2","SYM","MIX","CUT","RES"},
        {"ENV","KEY","SPD","WAV","SLT","SRC","DST","AMT"}
    };
    if (panel.page == Voice) {
        for (int i = 0; i <= 10; ++i) d.Rect(9 + i*22, 52, 1, 100, grid);
        for (int i = 0; i <= 4; ++i) d.Rect(9, 52 + i*25, 221, 1, grid);
        for (int c : {1, 0}) {
            d.BeginTrace();
            for (int i = 0; i < 80; ++i) {
                float x = 10 + i * 220.f / 79;
                float y = 90 + c * 24 - 4 * panel.scope[c][(panel.scope_head + i) % 80];
                d.Point(x, y);
            }
            d.EndTrace(c ? orange : mint);
        }
    } else if (panel.page == Tone) {
        static const char* const ratios[] = {"1:4","1:2","2:3","1:1","6:5","5:4","4:3","3:2","2:1","3:1","4:1"};
        std::snprintf(line, sizeof(line), "%s   GRV %d%%", ratios[Choice(v[0], Intervals)], int(100*v[1]+.5f));
        d.Label(120, 77, line, 25, mint);
        std::snprintf(line, sizeof(line), "%d Hz   Q %d%%", int(23.4375f * std::exp2(9*v[6])+.5f), int(100*v[7]+.5f));
        d.Label(120, 124, line, 23, orange);
    } else {
        static const char* const waves[] = {"SIN","TRI","PLS","SAW","RMP"};
        static const char* const sources[] = {"CV3","CV4","LFO","ENV","KEY"};
        int dest = destinations[Choice(v[6], Destinations)];
        int hz100 = int(100 * (panel.clockPeriod ? 1000.f / panel.clockPeriod : LfoHz(v[2])) + .5f);
        std::snprintf(line, sizeof(line), "%s  %d.%02d %s", waves[Choice(v[3], Waves)], hz100/100, hz100%100, panel.clockPeriod ? "CLK" : "Hz");
        d.Label(120, 77, line, 23, mint);
        std::snprintf(line, sizeof(line), "%d %s > %s %+d%%", 1+Choice(v[4], Slots), sources[Choice(v[5], Sources)],
                      dest < Interval ? tags[Voice][dest+4] : tags[Tone][dest-Interval], int(std::round(200*v[7]-100)));
        d.Label(120, 124, line, 21, orange);
    }
    for (int i = 0; i < 8; ++i) {
        float x = 9 + (i % 4)*57, y = 172 + (i / 4)*38;
        d.Label(x+24, y, tags[panel.page][i], 18, ink);
        d.Rect(x, y+12, 48, 7, grid);
        d.Rect(x, y+12, 48*v[i], 7, i < 4 ? mint : orange);
        if (panel.pickup[i]) {
            d.Rect(x+46*panel.knobs[i], y+9, 3, 7, ink);
            d.Rect(x+46*panel.targets[i], y+16, 3, 7, orange);
        }
    }
}
} // namespace mesoshatter
