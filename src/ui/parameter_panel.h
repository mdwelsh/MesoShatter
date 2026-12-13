#pragma once

#include <cmath>
#include <cstdint>
#include <cstdio>

namespace mesoshatter
{
// Written only by audio; copied under a short IRQ lock before drawing.
struct PanelState
{
    float controls[8] = {};
    float knobs[4] = {};
    bool pickup[4] = {};
    unsigned selected_channel = 0;
    float pitch = 0.f; // Keyed pitch of the selected channel, in semitones from C4.
    float envelope = 0.f;
    bool gate = false;
    int8_t scope[2][80] = {};
    unsigned scope_head = 0;
};

template <typename Display, typename Font>
void DrawPanel(Display& display, const Font& font, const PanelState& state)
{
    auto text = [&](int x, int y, const char* label) {
        display.SetCursor(x, y);
        display.WriteString(label, font, true);
    };
    display.Fill(false);
    for(unsigned channel = 0; channel < 2; ++channel)
    {
        const int x = channel * 14;
        const bool selected = channel == state.selected_channel;
        display.DrawRect(x, 0, x + 10, 7, true, selected);
        display.SetCursor(x + 2, 0);
        display.WriteString(channel == 0 ? "L" : "R", font, !selected);
    }
    const int midi = static_cast<int>(std::round(state.pitch)) + 60;
    static const char* notes[] = {
        "C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"};
    char pitch[32];
    const int cents = static_cast<int>(std::round(
        (state.pitch - (midi - 60)) * 100.f));
    std::snprintf(pitch, sizeof(pitch), "%s%d%+03d", notes[midi % 12],
                  midi / 12 - 1, cents);
    text(30, 0, pitch);
    display.DrawRect(86, 1, 91, 6, true, state.gate);
    display.DrawRect(96, 1, 127, 6, true);
    const int level = static_cast<int>(state.envelope * 28.f);
    if(level > 0)
        display.DrawRect(98, 3, 97 + level, 4, true, true);
    display.DrawLine(0, 9, 127, 9, true);

    // A rolling 20 ms trace of the actual, enveloped audio output.
    for(int x = 0; x < 80; x += 4)
        display.DrawPixel(x, 21, true);
    int previous = 21;
    for(unsigned x = 0; x < 80; ++x)
    {
        const int y = 21 - state.scope[state.selected_channel][(state.scope_head + x) % 80];
        if(x > 0)
            display.DrawLine(x - 1, previous, x, y, true);
        previous = y;
    }
    display.DrawLine(83, 12, 83, 31, true);

    // Envelope silhouette. Nonlinear widths keep short stages visible.
    const int attack = 3 + static_cast<int>(state.controls[0] * 7.f);
    const int decay = 3 + static_cast<int>(state.controls[1] * 7.f);
    const int release = 3 + static_cast<int>(state.controls[3] * 7.f);
    const int sustain = 30 - static_cast<int>(state.controls[2] * 17.f);
    display.DrawLine(87, 30, 87 + attack, 13, true);
    display.DrawLine(87 + attack, 13, 87 + attack + decay, sustain, true);
    display.DrawLine(87 + attack + decay, sustain, 126 - release, sustain, true);
    display.DrawLine(126 - release, sustain, 126, 30, true);

    static const char* labels[] = {"ATK", "DEC", "SUS", "REL",
                                   "CHA", "SHP", "FLD", "ANI"};
    for(int i = 0; i < 8; ++i)
    {
        const int x = (i % 4) * 32;
        const int y = i < 4 ? 34 : 49;
        text(x, y, labels[i]);
        if(i >= 4 && state.pickup[i - 4])
            text(x + 18, y, "*");
        const int top = y + 9;
        display.DrawRect(x, top, x + 28, top + 4, true);
        if(i == 7)
        {
            // Bipolar detune: fill away from the center, mark zero.
            const float centered = 2.f * state.controls[i] - 1.f;
            const int end = x + 14 + static_cast<int>(12.f * centered * std::abs(centered));
            display.DrawLine(x + 14, top + 2, end, top + 2, true);
            display.DrawPixel(x + 14, top - 1, true);
        }
        else
        {
            const int width = static_cast<int>(state.controls[i] * 26.f);
            if(width > 0)
                display.DrawRect(x + 1, top + 1, x + width, top + 3, true, true);
            if(i >= 4)
            {
                const int marker = x + 1 + static_cast<int>(state.knobs[i - 4] * 26.f);
                display.DrawPixel(marker, top - 1, true);
            }
        }
    }
}
} // namespace mesoshatter
