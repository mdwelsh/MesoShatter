#pragma once
#include "channel_settings.h"

namespace mesosphere {
// Display and sound share a snapshot of the same smoothed gesture.
struct Gesture {
    float x = 0, y = 0;
    VoiceOffsets offsets{};
    unsigned ticks = 0; // 1 ms per block; zero means no contact
    unsigned channels = 3; // bit 0 = L, bit 1 = R
};
} // namespace mesosphere
