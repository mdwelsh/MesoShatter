#pragma once
#include <cstdint>
#include "dsp/channel_settings.h"

namespace mesoshatter
{
// PEC11R-4220F-S0024: four Gray-code edges per detent. A closes first CW.
class DetentDecoder
{
  public:
    int Sample(bool a, bool b)
    {
        const unsigned next = unsigned(a) | (unsigned(b) << 1);
        if(previous_ == 4 || (previous_ ^ next) == 3)
            edges_ = 0; // Initial sample or skipped state: no inferred direction.
        else
        {
            static constexpr int8_t delta[16] = {
                 0,  1, -1,  0,
                -1,  0,  0,  1,
                 1,  0,  0, -1,
                 0, -1,  1,  0,
            };
            edges_ += delta[previous_ * 4 + next];
        }
        previous_ = next;
        const int step = edges_ / 4;
        edges_ -= step * 4;
        return step;
    }

  private:
    unsigned previous_ = 4;
    int edges_ = 0;
};

inline Page TurnPage(Page page, int step)
{
    return static_cast<Page>((static_cast<int>(page) + step + 3) % 3);
}
} // namespace mesoshatter
