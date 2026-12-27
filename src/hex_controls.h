#pragma once
#include "dsp/performance.h"

namespace mesoshatter {
// Trill Hex (firmware >= 3), 12-bit centroid mode. Status followed by
// 4 big-endian locations and 4 sizes for Y, then the same for X.
// Ranges: Bela's Trill library, trillRescaleFactors[HEX].
inline Contact DecodeHex(const uint8_t* report) {
    auto word = [&](int i) { return (int(report[1 + 2*i]) << 8) | report[2 + 2*i]; };
    const int y = word(0), x = word(8), size = word(4);
    if (!(report[0] & 0x80) || x > 1664 || y > 1920
        || !size || size == 0xffff || !word(12) || word(12) == 0xffff) return {};
    // Rev C, datasheet fig. 9: viewed from the playing surface, Y increases up.
    return {x / 832.f - 1.f, y / 960.f - 1.f, Unit(size / 4000.f)};
}

// CV_OUT_1 = PA4 / DAC1, CV_OUT_2 = PA5 / DAC2. U13 has a gain of
// 1 + 62k/120k and no negative bias: zero modulation is midscale.
inline uint16_t AxisDac(float v) {
    return uint16_t(Unit(.5f + .5f * v) * 4095.f + .5f);
}

// J_AUDIO_IN_R normals to L. The board can't tell a disconnected jack
// from silence, so only FUNCTION + encoder push enables the multipliers.
struct HexControls {
    bool ring = false;
    bool Push(bool function, bool push) {
        if (function && push) ring = !ring;
        return push && !function;
    }
    float Audio(float voice, float input) const {
        if (!ring) return voice;
        // U1 inverts and attenuates by 10. Nominal ±5 V becomes ±0.5 V
        // at the Seed's nominal ±1.8 V input. Verify gain on the bench.
        return Performance::Ring(voice, -3.6f * input);
    }
};

// One-way handoff. Producer runs in the foreground with IRQs masked for
// the copy only; consumer runs at 1 kHz. Never sustain a note on a dead bus.
struct TouchLatch {
    Contact last{};
    unsigned remaining = 0;
    void Publish(Contact c) { last = c; remaining = 60; }
    Contact Tick() {
        if (!remaining) return {};
        --remaining;
        return last;
    }
};
} // namespace mesoshatter
