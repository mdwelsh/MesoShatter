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

// Point-up Hex, normalized independently in X and Y. Project onto the
// right, upper-left and lower-left normals. Subtracting the middle projection
// leaves just the two adjacent sides, with opposite edges giving opposite signs.
inline VoiceOffsets HexSides(float x, float y) {
    const float right = x, upperLeft = y - .5f*x, lowerLeft = -y - .5f*x;
    const float high = std::max(right, std::max(upperLeft, lowerLeft));
    const float low = std::min(right, std::min(upperLeft, lowerLeft));
    const float middle = -(high + low); // The three projections sum to zero.
    // Radius is one everywhere on the rim, including the six vertices.
    const float radius = std::max(high, -low);
    constexpr float dead = .04f;
    if (radius <= dead) return {};
    const float scale = Unit((radius - dead) / (1.f - dead)) / (high - low);
    return {(right - middle)*scale, (middle - lowerLeft)*scale, (upperLeft - middle)*scale};
}

// Display and sound share a snapshot of the same smoothed gesture.
struct Gesture {
    float x = 0, y = 0;
    VoiceOffsets offsets{};
    unsigned ticks = 0; // 1 ms per block; zero means no contact
    unsigned channels = 3; // bit 0 = L, bit 1 = R
};

// Tick once per 32-sample block. axis[] is the touch alone, not the sum
// with external CV. Smoothing never changes either stored channel patch.
struct Performance {
    float axis[2] = {};

    bool Track(Contact touch, bool gate, Gesture& view) {
        for (int i = 0; i < 2; ++i) {
            const float target = (i ? touch.y : touch.x) * touch.size;
            axis[i] += 0.2f * (target - axis[i]);
            if (!touch.size && std::abs(axis[i]) < 2e-6f) axis[i] = 0;
        }
        view.x = axis[0];
        view.y = axis[1];
        view.offsets = HexSides(axis[0], axis[1]);
        view.ticks = touch.size > 0.f ? view.ticks % 4096 + 1 : 0;
        return gate || touch.size > 0.f;
    }

    // Carrier and voice in normalized units: an unpatched input is +1.
    static float Ring(float voice, float carrier) {
        return std::max(-1.f, std::min(1.f, voice * carrier));
    }
};
} // namespace mesoshatter
