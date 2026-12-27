#pragma once

#include <cmath>
#include <cstdint>
#include "channel_settings.h"

namespace mesoshatter {
// A single contact, centered bipolar X/Y (+right, +up) and normalized size.
// Pack into one lock-free mailbox word. A released or lost contact is zero.
struct Contact {
    float x, y, size;

    uint32_t encode() const {
        if (size <= 0.f) return 0;
        auto axis = [](float v) {
            return uint32_t(std::round(std::max(-1.f, std::min(v, 1.f)) * 1023) + 1023);
        };
        return axis(x) | (axis(y) << 11) | (uint32_t(std::round(Unit(size) * 1023)) << 22);
    }
    static Contact decode(uint32_t data) {
        if (!data) return {};
        auto axis = [](uint32_t v) { return (int(v & 2047) - 1023) / 1023.f; };
        return {axis(data), axis(data >> 11), (data >> 22) / 1023.f};
    }
};

// Tick once per 32-sample block. axis[] is the touch alone, not the sum
// with external CV. Smoothing never changes either stored channel patch.
struct Performance {
    float axis[2] = {};

    bool Tick(Contact touch, bool gate, float& cv3, float& cv4) {
        for (int i = 0; i < 2; ++i) {
            const float target = (i ? touch.y : touch.x) * touch.size;
            axis[i] += 0.2f * (target - axis[i]);
            if (!touch.size && std::abs(axis[i]) < 2e-6f) axis[i] = 0;
        }
        cv3 += axis[0];
        cv4 += axis[1];
        return gate || touch.size > 0.f;
    }

    // Carrier and voice in normalized units: an unpatched input is +1.
    static float Ring(float voice, float carrier) {
        return std::max(-1.f, std::min(1.f, voice * carrier));
    }
};
} // namespace mesoshatter
