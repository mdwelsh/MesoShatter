#pragma once
#include "daisy_seed.h"
#include "instrument.h"

namespace mesosphere {
// Both carriers have the same audio clock, eight pots and four bipolar CVs.
// Board entry points own their switches, gate source and output routing.
class SeedEngine : public Instrument {
  public:
    template<class Hardware>
    void Init(Hardware& hw) {
        hw.Init();
        hw.seed.SetAudioSampleRate(daisy::SaiHandle::Config::SampleRate::SAI_32KHZ);
        hw.seed.SetAudioBlockSize(frames);
        const float control_rate = hw.seed.AudioCallbackRate();
        for(auto& pot : hw.pot) pot.SetSampleRate(control_rate);
        for(auto& cv : hw.cv) cv.SetSampleRate(control_rate);
    }

    template<class Hardware, class Output>
    void Process(Hardware& hw, bool gate, bool toggle, Page page, Output output) {
        float pots[8];
        for(int i = 0; i < 8; ++i) pots[i] = Unit(hw.pot[i].Value());
        float cv[] = {60.f * hw.cv[0].Value(), 60.f * hw.cv[1].Value(),
                             hw.cv[2].Value(), hw.cv[3].Value()};
        const bool clock = hw.gate_in2.State();
        Render(pots, cv, gate, toggle, page, clock && !clock_high_, output);
        clock_high_ = clock;
    }
  private:
    bool clock_high_ = false;
};
} // namespace mesosphere
