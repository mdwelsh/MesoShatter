// c++ -std=c++14 -O2 -Wall -Wextra -fsanitize=address,undefined -Isrc tests/stereo_test.cpp -o /tmp/mesoshatter-stereo-test
#include "instrument.h"
#include <cassert>
#include <cstring>
#include <random>

using namespace mesoshatter;

void CheckBanks() {
    ChannelSettings settings;
    float knobs[] = {0.01f, 0.2f, 1.f, 0.5f, 0.1f, 0.2f, 0.3f, 0.4f};
    settings.Update(knobs, false, Voice);
    assert(settings.Selected() == 0);
    settings.Update(knobs, true, Voice);
    assert(settings.Selected() == 1 && !settings.Acquired(4));
    knobs[4] = 0.6f;
    settings.Update(knobs, false, Voice);
    assert(settings.Value(1, Chaos) == 0.8f);
    knobs[4] = 0.9f;
    settings.Update(knobs, false, Voice);
    assert(settings.Acquired(4) && settings.Value(1, Chaos) == 0.9f);
    settings.Update(knobs, true, Voice);
    assert(settings.Selected() == 0 && !settings.Acquired(4));
    assert(settings.Value(0, Chaos) == 0.1f);
    knobs[4] = 0.05f;
    settings.Update(knobs, false, Voice);
    assert(settings.Value(0, Chaos) == 0.05f && settings.Value(1, Chaos) == 0.9f);
    for (int i = 1; i < 4; ++i) assert(settings.Value(0, i) == knobs[i+4]);
    settings.Update(knobs, false, Tone);
    knobs[0] = 0.7f;
    settings.Update(knobs, false, Tone);
    assert(settings.Value(0, Interval) == 0.7f);
    settings.Update(knobs, false, Voice);
    assert(!settings.Acquired(0) && settings.State().adsr[0] == 0.01f);
    settings.Update(knobs, false, Mod);
    knobs[4] = 0.67f; // route change must re-arm pickup on knobs 6-8
    knobs[7] = 1.f;
    settings.Update(knobs, false, Mod);
    assert(!settings.Acquired(7) && settings.State().channels[0].routes[2].depth == 0.5f);
}

void CheckAudio() {
    Instrument synth;
    Patch patch;
    patch.channels[1] = patch.channels[0];
    synth.banks.Restore(patch, 0);
    float knobs[] = {0, 0, 1, 0, 0, 0, 0, 0.5f};
    float cv[4] = {};
    float audio[2][32];
    auto render = [&](bool gate) {
        synth.Render(knobs, cv, gate, false, Voice, false,
            [&](int ch, int i, float y) { audio[ch][i] = y; });
    };
    for (int i = 0; i < 32; ++i) {
        render(true);
        for (int j = 0; j < 32; ++j) assert(audio[0][j] == audio[1][j]);
    }
    knobs[4] = 0.8f;
    knobs[5] = 0.7f;
    knobs[6] = 0.25f;
    double difference = 0;
    for (int i = 0; i < 1000; ++i) {
        render(true);
        for (int j = 0; j < 32; ++j) difference += std::abs(audio[0][j] - audio[1][j]);
    }
    assert(difference > 100);
    for (int i = 0; i < 100; ++i) render(false);
    assert(synth.panel.envelope == 0.f);
    assert(audio[0][31] == 0.f && audio[1][31] == 0.f);
}

// Measure one second after settling; A3 and its suboctaves land on whole Hz.
float Magnitude(const Patch::Channel& ch, int hz, float gain = 1.f) {
    PendulumVoice voice;
    voice.Reset();
    double re = 0, im = 0;
    for (int i = -16000; i < 32000; ++i) {
        if (i % 32 == 0) voice.Configure(-3.f, ch.values);
        const float sample = voice.Next(gain);
        if (i < 0) continue;
        const double phase = 6.283185307179586 * hz * i / 32000.;
        re += sample * std::cos(phase);
        im += sample * std::sin(phase);
    }
    return std::hypot(re, im) / 16000.;
}

void CheckTimbre() {
    Patch::Channel ch;
    assert(Magnitude(ch, 220) > 0.65f && Magnitude(ch, 110) < 0.001f);
    ch.values[Sub1] = ch.values[Sub2] = 1.f;
    assert(Magnitude(ch, 110) > 0.2f && Magnitude(ch, 55) > 0.2f);
    ch = {};
    ch.values[Chaos] = 1.f;
    ch.values[Interval] = 0.7f;
    assert(Magnitude(ch, 330) > 0.1f && Magnitude(ch, 220) < 0.02f);
    const float original = Magnitude(ch, 330);
    ch.values[Gravity] = 0.f;
    assert(std::abs(Magnitude(ch, 330) - original) > 0.01f);
    ch = {};
    ch.values[Fold] = 0.35f;
    assert(Magnitude(ch, 440) < 0.001f);
    ch.values[Symmetry] = 0.75f;
    assert(Magnitude(ch, 440) > 0.05f);
    ch.values[Mix] = 0.f;
    assert(Magnitude(ch, 440) < 0.001f && Magnitude(ch, 220) > 0.65f);
    ch.values[Cutoff] = 0.f;
    assert(Magnitude(ch, 220) < 0.02f);
    ch.values[Cutoff] = 0.36f;
    const float damped = Magnitude(ch, 220);
    ch.values[Resonance] = 1.f;
    assert(Magnitude(ch, 220) > 2.f * damped);
    ch.values[EnvDepth] = 1.f;
    assert(Magnitude(ch, 220, 0.35f) < 0.05f);
}

void CheckModulation() {
    Patch::Channel ch;
    float values[Controls];
    ch.routes[2] = {0.5f, 0.2f, 0.f};
    ch.routes[3] = {0.75f, 0.3f, 1.f};
    Modulate(ch, 0.5f, -1.f, 0.3f, 0.6f, 0.f, values);
    assert(values[Shape] == 0.5f && values[Fold] == 0.f);
    assert(values[Cutoff] == 0.7f && values[Chaos] == 0.6f);
    Clock clock;
    clock.Tick(true);
    assert(!clock.Period());
    for (int i = 0; i < 99; ++i) clock.Tick(false);
    clock.Tick(true);
    assert(clock.Period() == 100);
    Modulator lfo;
    for (int wave = 0; wave < Waves; ++wave) {
        ch.values[Wave] = wave / 4.f;
        float low = 1, high = -1;
        for (int i = 0; i < 100; ++i) {
            const float v = lfo.Tick(ch.values, i == 0, clock.Period());
            low = std::min(low, v);
            high = std::max(high, v);
        }
        assert(low < -0.95f && high > 0.95f);
    }
    for (int i = 0; i < 201; ++i) clock.Tick(false);
    assert(!clock.Period());
}

struct BoundsDisplay {
    int x = 0, y = 0;
    void Fill(bool) {}
    void DrawPixel(int a, int b, bool) { assert(a >= 0 && a < 128 && b >= 0 && b < 64); }
    void DrawLine(int a, int b, int c, int d, bool on)
    { DrawPixel(a, b, on); DrawPixel(c, d, on); }
    void DrawRect(int a, int b, int c, int d, bool on, bool = false)
    { assert(a <= c && b <= d); DrawLine(a, b, c, d, on); }
    void SetCursor(int a, int b) { x = a; y = b; }
    void WriteString(const char* s, int, bool)
    { assert(x + 6 * std::strlen(s) <= 128 && y + 8 <= 64); }
};

void CheckExtremes() {
    PendulumVoice voice;
    voice.Reset();
    Patch::Channel ch;
    BoundsDisplay display;
    PanelState state;
    std::mt19937 rng(43);
    for (int block = 0; block < 18000; ++block) {
        for (auto& v : ch.values) v = (rng() % 101) / 100.f;
        if (block % 3 == 0) std::fill(ch.values, ch.values + Controls, 1.f);
        voice.Configure(block % 2 ? 48.f : -48.f, ch.values);
        for (int i = 0; i < 32; ++i) {
            const float y = voice.Next(1.f);
            assert(std::isfinite(y) && std::abs(y) < 20.f);
        }
        for (auto& v : state.controls) v = (rng() % 101) / 100.f;
        for (auto& v : state.knobs) v = (rng() % 101) / 100.f;
        for (auto& v : state.pickup) v = rng() % 2;
        state.selected_channel = block % 2;
        state.page = Page(block % 3);
        state.clockPeriod = block % 2 ? 10 : 0;
        state.pitch = int(rng() % 9601) * 0.01f - 48.f;
        state.envelope = (rng() % 101) / 100.f;
        state.gate = block % 2;
        state.scope_head = block % 80;
        for (auto& channel : state.scope)
            for (auto& v : channel) v = int(rng() % 19) - 9;
        DrawPanel(display, 0, state);
    }
}

int main() {
    CheckBanks();
    CheckAudio();
    CheckTimbre();
    CheckModulation();
    CheckExtremes();
    std::puts("PASS: pickup, stereo, harmonics, LPG, modulation, clock, stability, OLED");
}
