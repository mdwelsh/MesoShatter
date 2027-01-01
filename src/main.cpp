#include "seed_engine.h"
#include "board_hardware.h"
// Size-optimize the TFT, menu and storage code, not the voice DSP above.
#pragma GCC push_options
#pragma GCC optimize ("Os")
#include "hex_hardware.h"
#pragma GCC pop_options

using namespace daisy;
namespace {
mesosphere::BoardHardware hw;
mesosphere::SeedEngine synth;
mesosphere::HexHardware hex;

void AudioCallback(AudioHandle::InputBuffer in, AudioHandle::OutputBuffer out, size_t) {
    hw.UpdateAllControls();
    const bool gate = hex.controls.Tick(synth.banks, synth.panel.gesture, hex.touch.Tick(),
                                       hw.gate_in1.State(), hw.function_down,
                                       hw.encoder_push.RisingEdge(), hw.turn);
    const auto& axes = hex.controls.performance.axis;
    hw.seed.dac.WriteValue(DacHandle::Channel::ONE, mesosphere::AxisDac(axes[0]));
    hw.seed.dac.WriteValue(DacHandle::Channel::TWO, mesosphere::AxisDac(axes[1]));
    synth.Process(hw, gate, false, hex.controls.menu.page,
                  [&](int ch, int i, float y) { out[ch][i] = hex.controls.Audio(y, in[ch][i]); });
}
}

int main() {
    synth.Init(hw);
    hw.seed.dac.WriteValue(DacHandle::Channel::BOTH, mesosphere::AxisDac(0));
    hex.Init(hw.seed.qspi);
    hw.seed.StartAudio(AudioCallback);
    while(true) hex.Service(synth.panel, synth.banks);
}
