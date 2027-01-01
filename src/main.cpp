#include "seed_engine.h"
#include "compact_hardware.h"
#ifdef MESOSPHERE_HEX
// Size-optimize the TFT, menu and storage code, not the voice DSP above.
#pragma GCC push_options
#pragma GCC optimize ("Os")
#include "hex_hardware.h"
#pragma GCC pop_options
#else
#include "seed_oled.h"
#endif

using namespace daisy;
namespace {
mesosphere::CompactHardware hw;
mesosphere::SeedEngine synth;
#ifdef MESOSPHERE_HEX
mesosphere::HexHardware hex;
#endif

void AudioCallback(AudioHandle::InputBuffer in, AudioHandle::OutputBuffer out, size_t) {
    hw.UpdateAllControls();
#ifdef MESOSPHERE_HEX
    const bool gate = hex.controls.Tick(synth.banks, synth.panel.gesture, hex.touch.Tick(),
                                       hw.gate_in1.State(), hw.function_down,
                                       hw.encoder_push.RisingEdge(), hw.turn);
    const auto& axes = hex.controls.performance.axis;
    hw.seed.dac.WriteValue(DacHandle::Channel::ONE, mesosphere::AxisDac(axes[0]));
    hw.seed.dac.WriteValue(DacHandle::Channel::TWO, mesosphere::AxisDac(axes[1]));
    synth.Process(hw, gate, false, hex.controls.menu.page,
                  [&](int ch, int i, float y) { out[ch][i] = hex.controls.Audio(y, in[ch][i]); });
#else
    synth.Process(hw, hw.gate_in1.State(), hw.encoder_push.RisingEdge(), hw.page,
                  [&](int ch, int i, float y) { out[ch][i] = y; });
#endif
}
}

int main() {
    synth.Init(hw);
#ifdef MESOSPHERE_HEX
    hw.seed.dac.WriteValue(DacHandle::Channel::BOTH, mesosphere::AxisDac(0));
    hex.Init(hw.seed.qspi);
    hw.seed.StartAudio(AudioCallback);
    while(true) hex.Service(synth.panel, synth.banks);
#else
    hw.seed.dac.WriteValue(DacHandle::Channel::BOTH, 0);
    oled::ShowBootScreen();
    hw.seed.StartAudio(AudioCallback);
    oled::Service(synth);
#endif
}
