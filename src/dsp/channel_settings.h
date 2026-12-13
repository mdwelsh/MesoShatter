#pragma once

#include <cmath>

namespace mesoshatter
{
// Four timbre controls per output. Inactive banks retain their base values;
// live CV is applied to both banks separately by the audio callback.
class ChannelSettings
{
  public:
    void Update(const float knobs[4], bool toggle)
    {
        if(!initialized_)
        {
            for(int i = 0; i < 4; ++i)
                values_[0][i] = previous_[i] = knobs[i];
            initialized_ = true;
        }
        if(toggle)
        {
            selected_ ^= 1;
            for(int i = 0; i < 4; ++i)
                acquired_[i] = false;
        }
        for(int i = 0; i < 4; ++i)
        {
            const float target = values_[selected_][i];
            // Pick up near, or when crossing, the stored value. Merely
            // switching banks never replaces a sound with the current knobs.
            if(std::abs(knobs[i] - target) <= 0.015f
               || (!toggle && (previous_[i] - target) * (knobs[i] - target) <= 0.f))
                acquired_[i] = true;
            if(acquired_[i])
                values_[selected_][i] = knobs[i];
            previous_[i] = knobs[i];
        }
    }

    unsigned Selected() const { return selected_; }
    float Value(unsigned channel, unsigned control) const { return values_[channel][control]; }
    bool Acquired(unsigned control) const { return acquired_[control]; }

  private:
    // Start R with a contrasting pendulum tone; L follows the knobs at boot.
    float values_[2][4] = {{0.f, 0.f, 0.f, 0.5f}, {0.8f, 0.7f, 0.25f, 0.5f}};
    float previous_[4] = {};
    bool acquired_[4] = {true, true, true, true};
    unsigned selected_ = 0;
    bool initialized_ = false;
};
} // namespace mesoshatter
