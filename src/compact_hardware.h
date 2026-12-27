#pragma once
#include "daisy_seed.h"
#include "navigation.h"

namespace mesoshatter
{
// Do not run the Dev Kit initializer here: it drives the encoder as USART1,
// claims the OLED pins and configures three otherwise unused LED outputs.
struct CompactHardware
{
    daisy::DaisySeed seed;
    daisy::AnalogControl pot[8], cv[4];
    daisy::GateIn gate_in1, gate_in2;
    daisy::Switch encoder_push, function;
    daisy::GPIO phase_a, phase_b;
    DetentDecoder encoder;
    Page page = Voice;
    int turn = 0;
    bool function_down = false;

    void Init()
    {
        using namespace daisy;
        seed.Init(true);
        phase_a.Init(daisy::seed::D13, GPIO::Mode::INPUT, GPIO::Pull::PULLUP);
        phase_b.Init(daisy::seed::D14, GPIO::Mode::INPUT, GPIO::Pull::PULLUP);
        encoder_push.Init(daisy::seed::D7);
        function.Init(daisy::seed::D0);
        gate_in1.Init(daisy::seed::D10);
        gate_in2.Init(daisy::seed::D21);

        // Analog channels, scan order and timing are unchanged from the Dev Kit.
        AdcChannelConfig adc[5];
        const auto speed = AdcChannelConfig::ConversionSpeed::SPEED_810CYCLES_5;
        adc[0].InitMux(daisy::seed::D15, 8, daisy::seed::D24, daisy::seed::D25,
                       daisy::seed::D26, speed);
        const Pin inputs[] = {daisy::seed::D18, daisy::seed::D17,
                              daisy::seed::D16, daisy::seed::D19};
        for(size_t i = 0; i < 4; ++i)
            adc[i + 1].InitSingle(inputs[i], speed);
        seed.adc.Init(adc, 5);
        for(size_t i = 0; i < 8; ++i)
            pot[i].Init(seed.adc.GetMuxPtr(0, i), 1000.f);
        for(size_t i = 0; i < 4; ++i)
            cv[i].InitBipolarCv(seed.adc.GetPtr(i + 1), 1000.f);
        seed.adc.Start();

        DacHandle::Config dac;
        dac.bitdepth = DacHandle::BitDepth::BITS_12;
        dac.buff_state = DacHandle::BufferState::DISABLED;
        dac.mode = DacHandle::Mode::POLLING;
        dac.chn = DacHandle::Channel::BOTH;
        seed.dac.Init(dac);
    }

    void UpdateAllControls()
    {
        for(auto& p : pot) p.Process();
        for(auto& c : cv) c.Process();
        encoder_push.Debounce();
        function.Debounce();
        if (function.RisingEdge() || function.Pressed()) function_down = true;
        if (function.FallingEdge()) function_down = false;
        turn = encoder.Sample(phase_a.Read(), phase_b.Read());
#ifndef MESOSHATTER_HEX
        page = TurnPage(page, turn);
#endif
    }
};
} // namespace mesoshatter
