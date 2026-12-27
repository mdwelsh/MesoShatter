#pragma once

#include <algorithm>
#include <cmath>

namespace mesoshatter {

enum Page { Voice, Tone, Mod };
// First four entries retain the original Rack patch ordering. All stored values
// are normalized, including selectors, so physical pickup works on every page.
enum Control { Chaos, Shape, Fold, Animate, Interval, Gravity, Sub1, Sub2,
               Symmetry, Mix, Cutoff, Resonance, EnvDepth, Tracking, Rate, Wave, Controls };
enum Source { Cv3, Cv4, Lfo, Envelope, Key, Sources };
enum Waveform { SineWave, Triangle, Pulse, Saw, Ramp, Waves };
constexpr float ratios[] = {0.25f, 0.5f, 2.f/3.f, 1.f, 1.2f, 1.25f, 4.f/3.f, 1.5f, 2.f, 3.f, 4.f};
constexpr Control destinations[] = {Shape, Fold, Cutoff, Chaos, Animate, Gravity,
                                    Sub1, Sub2, Symmetry, Mix, Resonance};
constexpr int Intervals = sizeof(ratios) / sizeof(*ratios);
constexpr int Destinations = sizeof(destinations) / sizeof(*destinations);
constexpr int Slots = 4;

inline float Unit(float v) { return std::max(0.f, std::min(v, 1.f)); }
inline int Choice(float v, int count) { return int(Unit(v) * (count - 1) + 0.5f); }
inline float LfoHz(float v) { return 0.01f * std::exp2(v * 13.287712f); }

// Per-block offsets, never part of the stored patch or pickup targets.
struct VoiceOffsets {
    float shape, fold, chaos;
};

struct Route {
    float source, destination, depth; // 0.5 = zero depth
};

struct Patch {
    float adsr[4] = {0.06f, 0.2f, 0.8f, 0.18f};
    struct Channel {
        float values[Controls] = {0, 0, 0, 0.5f, 0.3f, 0.5f, 0, 0,
                                  0.5f, 1, 1, 0, 0, 0, 0.5f, 0};
        Route routes[Slots] = {
            {0, 0, 1}, {0.25f, 0.1f, 1}, {0.5f, 0.2f, 0.5f}, {0.75f, 0.3f, 0.5f}
        };
    } channels[2];
    Patch() {
        channels[1].values[Chaos] = 0.8f;
        channels[1].values[Shape] = 0.7f;
        channels[1].values[Fold] = 0.25f;
    }
};

class ChannelSettings {
  public:
    void Restore(const Patch& patch, unsigned selected) {
        patch_ = patch;
        selected_ = selected & 1;
        both_ = selected == 2;
        restored_ = true;
        initialized_ = false;
    }

    void Update(const float knobs[8], bool toggle, Page page) {
        // On a secondary page start from known defaults, not arbitrary pot
        // positions (the ADC may still be settling when audio starts).
        if (!initialized_ && !restored_ && page == Voice) {
            std::copy(knobs, knobs + 4, patch_.adsr);
            std::copy(knobs + 4, knobs + 8, patch_.channels[0].values);
        }
        const bool change = !initialized_ || page != page_;
        if (toggle) selected_ ^= 1;
        page_ = page;
        // Avoid repeatedly re-arming all route knobs at an ADC boundary.
        int slot = Choice(knobs[4], Slots);
        if (!change && page == Mod && std::abs(knobs[4] * (Slots - 1) - slot_) < 0.53f)
            slot = slot_;
        for (int i = 0; i < 8; ++i) {
            bool reset = change || (toggle && (page != Voice || i >= 4));
            if (page == Mod && i >= 5 && slot != slot_) reset = true;
            if (reset) {
                acquired_[i] = false;
                anchor_[i] = knobs[i];
                linked_[i] = false;
            }
            if (page == Mod && i == 4) {
                acquired_[i] = true; // absolute slot selector, not a stored sound value
                continue;
            }
            float& target = Target(selected_, i, slot);
            if (knobs[i] == target || (!reset && knobs[i] != previous_[i] &&
                (std::abs(knobs[i] - target) <= 0.015f ||
                 (previous_[i] - target) * (knobs[i] - target) <= 0.f)))
                acquired_[i] = true;
            if (acquired_[i]) {
                target = knobs[i];
                // Mere pickup or ADC jitter must not copy all of L onto R.
                if (both_ && (page != Voice || i >= 4)) {
                    if (std::abs(knobs[i] - anchor_[i]) > .004f) linked_[i] = true;
                    if (linked_[i]) Target(1, i, slot) = knobs[i];
                }
            }
            previous_[i] = knobs[i];
        }
        slot_ = slot;
        initialized_ = true;
    }

    unsigned Selected() const { return selected_; }
    unsigned Mode() const { return both_ ? 2 : selected_; }
    void CycleMode() { Restore(patch_, (Mode() + 1) % 3); }
    int Slot() const { return slot_; }
    bool Acquired(int i) const { return acquired_[i]; }
    const Patch& State() const { return patch_; }
    float Value(unsigned ch, int i) const { return patch_.channels[ch].values[i]; }

  private:
    float& Target(unsigned channel, int i, int slot) {
        auto& ch = patch_.channels[channel];
        if (page_ == Voice) return i < 4 ? patch_.adsr[i] : ch.values[i - 4];
        if (page_ == Tone) return ch.values[Interval + i];
        if (i < 4) return ch.values[EnvDepth + i];
        auto& route = ch.routes[slot];
        if (i == 5) return route.source;
        if (i == 6) return route.destination;
        return route.depth;
    }

    Patch patch_;
    unsigned selected_ = 0;
    Page page_ = Voice;
    int slot_ = 0;
    float previous_[8] = {};
    float anchor_[8] = {};
    bool both_ = false, linked_[8] = {}, acquired_[8] = {};
    bool initialized_ = false, restored_ = false;
};
} // namespace mesoshatter
