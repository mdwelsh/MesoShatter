#pragma once

#include "channel_settings.h"

namespace mesoshatter {
// One control tick per millisecond. Two valid rising edges lock one LFO
// cycle to each clock period. An isolated pulse just resets phase.
class Clock {
  public:
    void Tick(bool edge) {
        if (elapsed_ <= 20000) ++elapsed_;
        if (period_ && elapsed_ > period_ * 2) period_ = 0;
        if (edge) {
            period_ = elapsed_ >= 10 && elapsed_ <= 10000 ? elapsed_ : 0;
            elapsed_ = 0;
        }
    }
    int Period() const { return period_; }
  private:
    int elapsed_ = 10001, period_ = 0;
};

class Modulator {
  public:
    float Tick(const float* values, bool reset, int period) {
        if (reset) phase_ = 0;
        const float p = phase_;
        phase_ += period ? 1.f / period : LfoHz(values[Rate]) * 0.001f;
        if (phase_ >= 1.f) phase_ -= 1.f;
        switch (Choice(values[Wave], Waves)) {
            case Triangle: return 1.f - 4.f * std::abs(p - 0.5f);
            case Pulse: return p < 0.5f ? 1.f : -1.f;
            case Saw: return 1.f - 2.f * p;
            case Ramp: return 2.f * p - 1.f;
            default: return std::sin(6.28318530718f * p);
        }
    }
  private:
    float phase_ = 0;
};

inline void Modulate(const Patch::Channel& ch, float cv3, float cv4, float lfo,
                     float envelope, float pitch, float* result, VoiceOffsets touch = {}) {
    const float inputs[Sources] = {cv3, cv4, lfo, envelope, pitch / 48.f};
    std::copy(ch.values, ch.values + Controls, result);
    result[Shape] += touch.shape;
    result[Fold] += touch.fold;
    result[Chaos] += touch.chaos;
    for (const auto& route : ch.routes) {
        const int dest = destinations[Choice(route.destination, Destinations)];
        const float signal = inputs[Choice(route.source, Sources)];
        result[dest] += signal * (2.f * route.depth - 1.f);
    }
    // Sum first so opposite routes cancel regardless of slot order.
    for (int dest : destinations) result[dest] = Unit(result[dest]);
}
} // namespace mesoshatter
