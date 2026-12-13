// Run on the host:
// c++ -std=c++14 -Wall -Wextra -fsanitize=address,undefined -Isrc \
//     tests/stereo_test.cpp -o /tmp/mesoshatter-stereo-test
#include "dsp/channel_settings.h"
#include "dsp/pendulum_voice.h"
#include "dsp/adsr_envelope.h"
#include "ui/parameter_panel.h"
#include <cassert>
#include <cstring>
#include <random>

void CheckBanks()
{
    mesoshatter::ChannelSettings settings;
    float knobs[] = {0.1f, 0.2f, 0.3f, 0.4f};
    settings.Update(knobs, false);
    assert(settings.Selected() == 0);
    settings.Update(knobs, true);
    assert(settings.Selected() == 1);
    assert(!settings.Acquired(0));
    assert(settings.Value(1, 0) == 0.8f);
    knobs[0] = 0.6f;
    settings.Update(knobs, false);
    assert(settings.Value(1, 0) == 0.8f);
    knobs[0] = 0.9f; // Cross the stored setting, acquiring the knob.
    settings.Update(knobs, false);
    assert(settings.Acquired(0));
    assert(settings.Value(1, 0) == 0.9f);
    assert(settings.Value(0, 0) == 0.1f);
    settings.Update(knobs, true);
    assert(settings.Selected() == 0);
    assert(!settings.Acquired(0));
    assert(settings.Value(0, 0) == 0.1f);
    knobs[0] = 0.05f;
    settings.Update(knobs, false);
    assert(settings.Value(0, 0) == 0.05f);
    assert(settings.Value(1, 0) == 0.9f);
    for(int i = 1; i < 4; ++i)
        assert(settings.Value(0, i) == knobs[i]);
}

void CheckAudio()
{
    mesoshatter::PendulumVoice left, right;
    mesoshatter::AdsrEnvelope envelope;
    envelope.Reset();
    left.Reset();
    right.Reset();
    left.Configure(0.f, 0.f, 0.f, 0.f, 0.5f);
    right.Configure(0.f, 0.f, 0.f, 0.f, 0.5f);
    envelope.Configure(true, 0.f, 0.f, 1.f, 0.f);
    for(int i = 0; i < 1024; ++i)
    {
        const float gain = envelope.Next();
        assert(left.Next(gain) == right.Next(gain));
    }
    right.Configure(0.f, 0.8f, 0.7f, 0.25f, 0.5f);
    double difference = 0;
    for(int i = 0; i < 32000; ++i)
    {
        const float gain = envelope.Next();
        const float l = left.Next(gain), r = right.Next(gain);
        assert(std::isfinite(l) && std::isfinite(r));
        difference += std::abs(l - r);
    }
    assert(difference > 100);
    envelope.Configure(false, 0.f, 0.f, 1.f, 0.f);
    for(int i = 0; i < 100; ++i)
    {
        const float gain = envelope.Next();
        left.Next(gain);
        right.Next(gain);
    }
    assert(envelope.Level() == 0.f);
    assert(left.Next(envelope.Level()) == 0.f);
    assert(right.Next(envelope.Level()) == 0.f);
}

struct BoundsDisplay
{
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

void CheckPanel()
{
    BoundsDisplay display;
    mesoshatter::PanelState state;
    std::mt19937 rng(123);
    std::uniform_real_distribution<float> unit(0, 1);
    for(int n = 0; n < 10000; ++n)
    {
        for(auto& v : state.controls) v = n < 2 ? float(n) : unit(rng);
        for(auto& v : state.knobs) v = n < 2 ? float(n) : unit(rng);
        for(auto& v : state.pickup) v = rng() % 2;
        state.selected_channel = n % 2;
        state.pitch = n < 2 ? (n == 0 ? -48.f : 48.f) : unit(rng) * 96.f - 48.f;
        state.envelope = n < 2 ? float(n) : unit(rng);
        state.gate = n % 2;
        state.scope_head = n % 80;
        for(auto& channel : state.scope)
            for(auto& v : channel) v = int(rng() % 19) - 9;
        mesoshatter::DrawPanel(display, 0, state);
    }
}

int main()
{
    CheckBanks();
    CheckAudio();
    CheckPanel();
    std::puts("PASS: channel retention/pickup, independent audio, shared envelope, OLED bounds");
}
