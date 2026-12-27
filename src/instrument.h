#pragma once

#include "dsp/adsr_envelope.h"
#include "dsp/modulation.h"
#include "dsp/pendulum_voice.h"
#include "ui/parameter_panel.h"

namespace mesoshatter {
// One 1 ms control tick, shared by the Seed callback and Rack adapter. Pitch
// inputs are semitones from C4; the other CVs are normalized bipolar values.
class Instrument {
  public:
    static constexpr int rate = 32000;
    static constexpr int frames = 32;
    ChannelSettings banks;
    PanelState panel;

    Instrument() {
        for (auto& voice : voices_) voice.Reset();
        envelope_.Reset();
    }

    template <typename Output>
    void Render(const float pots[8], const float cv[4], bool gate, bool toggle,
                Page page, bool clockEdge, Output output) {
        banks.Update(pots, toggle, page);
        clock_.Tick(clockEdge);
        panel.page = page;
        panel.clockPeriod = clock_.Period();
        panel.selected_channel = banks.Selected();
        panel.both = banks.Mode() == 2;
        panel.gate = gate;
        for (int i = 0; i < 8; ++i) {
            panel.knobs[i] = pots[i];
            panel.pickup[i] = !banks.Acquired(i);
        }
        const auto& patch = banks.State();
        const auto& e = patch.adsr;
        envelope_.Configure(gate, e[0], e[1], e[2], e[3]);
        for (unsigned i = 0; i < 2; ++i) {
            const auto& ch = patch.channels[i];
            const float pitch = std::max(-48.f, std::min(48.f, cv[i]));
            const float lfo = lfos_[i].Tick(ch.values, clockEdge, clock_.Period());
            float values[Controls];
            const auto& g = panel.gesture;
            Modulate(ch, cv[2], cv[3], lfo, envelope_.Level(), pitch, values,
                     (g.channels & (1u << i)) ? g.offsets : VoiceOffsets{});
            voices_[i].Configure(pitch, values);
            if (i != panel.selected_channel) continue;
            panel.pitch = pitch;
            auto* v = panel.controls;
            if (page == Voice) {
                std::copy(e, e + 4, v);
                std::copy(values, values + 4, v + 4);
            } else if (page == Tone) {
                std::copy(values + Interval, values + EnvDepth, v);
            } else {
                std::copy(values + EnvDepth, values + Controls, v);
                const auto& route = ch.routes[banks.Slot()];
                v[4] = float(banks.Slot()) / (Slots - 1);
                v[5] = route.source;
                v[6] = route.destination;
                v[7] = route.depth;
            }
            // A modulation sweep must not move the target for soft pickup.
            for (int k = 0; k < 8; ++k) {
                if (page == Tone) panel.targets[k] = ch.values[Interval + k];
                else if (page == Voice && k >= 4) panel.targets[k] = ch.values[k - 4];
                else panel.targets[k] = v[k];
            }
        }
        for (int i = 0; i < frames; ++i) {
            const float gain = envelope_.Next();
            for (int ch = 0; ch < 2; ++ch) {
                const float y = std::max(-1.f, std::min(1.f, voices_[ch].Next(gain)));
                output(ch, i, y);
                if (i % 8 == 7) panel.scope[ch][panel.scope_head] = int8_t(y * 9.f);
            }
            if (i % 8 == 7) panel.scope_head = (panel.scope_head + 1) % 80;
        }
        panel.envelope = envelope_.Level();
    }
  private:
    PendulumVoice voices_[2];
    Modulator lfos_[2];
    AdsrEnvelope envelope_;
    Clock clock_;
};
} // namespace mesoshatter
