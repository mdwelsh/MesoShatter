#pragma once

#include "channel_settings.h"

namespace mesoshatter {
// Topology-preserving two-pole state-variable filter at 32 kHz. Interpolate
// the prewarped cutoff between control ticks; only the envelope runs at audio rate.
class LowPassGate {
  public:
    void Configure(float cutoff, float resonance, float depth, float track, float pitch) {
        // Fully open with no envelope sweep is the original VCA. Fade the
        // filter in near the endpoint so moving the knob doesn't switch paths.
        const float blend = Unit(32.f * (1.f - cutoff) + 16.f * (depth + track));
        damping_ = 2.f - 1.7f * resonance;
        depth_ = depth;
        if (blend == 0 && mix_ == 0) {
            active_ = false;
            s1_ = s2_ = 0;
            return;
        }
        const float octaves = std::min(9.f, cutoff * 9.f + track * pitch / 12.f);
        const float hz = std::max(8.f, 23.4375f * std::exp2(octaves));
        const float target = std::tan(3.14159265f * hz / 32000.f);
        if (!active_) g_ = target;
        active_ = true;
        step_ = (target - g_) / 32.f;
        mixStep_ = (blend - mix_) / 32.f;
        targetMix_ = blend;
        remaining_ = 32;
    }

    float Next(float input, float envelope) {
        if (!active_) return input;
        if (remaining_) {
            g_ += step_;
            mix_ += mixStep_;
            if (--remaining_ == 0) mix_ = targetMix_;
        }
        // At full depth sweep roughly six octaves, without closing the
        // integrators completely at zero envelope.
        const float open = 1.f - 0.875f * depth_ * (1.f - envelope);
        const float g = g_ * open * open;
        const float band = (s1_ + g * (input - s2_)) / (1.f + g * (g + damping_));
        const float low = s2_ + g * band;
        s1_ = 2.f * band - s1_;
        s2_ = 2.f * low - s2_;
        return input + mix_ * (low - input);
    }
  private:
    float s1_ = 0, s2_ = 0, g_ = 0, step_ = 0, damping_ = 2, depth_ = 0;
    float mix_ = 0, mixStep_ = 0, targetMix_ = 0;
    int remaining_ = 0;
    bool active_ = false;
};
} // namespace mesoshatter
