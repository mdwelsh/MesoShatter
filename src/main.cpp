#include "instrument.h"
#ifdef MESOSHATTER_COMPACT
#include "compact_hardware.h"
#else
#include "eurorack_devkit.h"
#endif
#ifdef MESOSHATTER_HEX
// Size-optimize the TFT, menu and storage code, not the voice DSP above.
#pragma GCC push_options
#pragma GCC optimize ("Os")
#include "hex_hardware.h"
#pragma GCC pop_options
#else
#include "dev/oled_sh1106.h"
#endif
#include "util/scopedirqblocker.h"

using namespace daisy;

namespace
{
#ifdef MESOSHATTER_COMPACT
mesoshatter::CompactHardware hw;
#else
eurorack_devkit::Hardware hw;
#endif
mesoshatter::Instrument synth;
bool clock_high = false;
#ifdef MESOSHATTER_HEX
mesoshatter::HexHardware hex;
#else
bool display_available = false;
I2CHandle panel_bus;

// Send an entire page in one transaction instead of one transaction per pixel
// byte. A frame takes about 25 ms at 400 kHz; audio IRQs stay enabled throughout.
class PanelTransport
{
  public:
    using Config = SSD130xI2CTransport::Config;
    void Init(const Config& config)
    {
        address_ = config.i2c_address;
        // ShowBootScreen has already initialized the shared I2C1 peripheral.
    }
    void SendCommand(uint8_t command)
    {
        uint8_t packet[] = {0x00, command};
        Send(packet, sizeof(packet));
    }
    void SendData(uint8_t* data, size_t size)
    {
        uint8_t packet[129];
        packet[0] = 0x40;
        while(size)
        {
            const size_t count = std::min(size, sizeof(packet) - 1);
            std::copy(data, data + count, packet + 1);
            Send(packet, count + 1);
            data += count;
            size -= count;
        }
    }
  private:
    void Send(uint8_t* data, size_t size)
    {
        // A disconnected/faulty screen must not stall every subsequent frame.
        if(display_available
           && panel_bus.TransmitBlocking(address_, data, size, 20)
                  != I2CHandle::Result::OK)
            display_available = false;
    }
    uint8_t address_ = 0x3C;
};
OledDisplay<SH1106Driver<128, 64, PanelTransport>> display;

void ShowBootScreen()
{
    decltype(display)::Config config;
    auto& transport = config.driver_config.transport_config;
    transport.i2c_config.periph = I2CHandle::Config::Peripheral::I2C_1;
    transport.i2c_config.mode = I2CHandle::Config::Mode::I2C_MASTER;
    transport.i2c_config.speed = I2CHandle::Config::Speed::I2C_400KHZ;
    transport.i2c_config.pin_config.scl = seed::D11;
    transport.i2c_config.pin_config.sda = seed::D12;

    // On the Dev Kit this reclaims LED2/SW4. Probe both common addresses so
    // an absent display does not cause the driver's long transfer timeouts.
    if(panel_bus.Init(transport.i2c_config) != I2CHandle::Result::OK)
        return;
    System::Delay(100); // Allow the OLED's power supply to settle.
    uint8_t nop[] = {0x00, 0xE3}; // Command control byte, SH1106 NOP.
    transport.i2c_address = 0x3C;
    if(panel_bus.TransmitBlocking(transport.i2c_address, nop, sizeof(nop), 10)
       != I2CHandle::Result::OK)
    {
        transport.i2c_address = 0x3D;
        if(panel_bus.TransmitBlocking(transport.i2c_address, nop, sizeof(nop), 10)
           != I2CHandle::Result::OK)
            return;
    }

    display_available = true;
    display.Init(config);
    display.Fill(false);
    display.DrawRect(0, 0, 127, 63, true);
    display.SetCursor(10, 10);
    display.WriteString("MesoShatter", Font_7x10, true);
    display.SetCursor(10, 28);
    display.WriteString("DUAL CHAOS", Font_7x10, true);
    display.SetCursor(10, 46);
    display.WriteString("LIVE CONTROL", Font_6x8, true);
    display.Update();
}

#endif

void AudioCallback(AudioHandle::InputBuffer in,
                   AudioHandle::OutputBuffer out,
                   size_t)
{
    hw.UpdateAllControls();
    const bool clock = hw.gate_in2.State();
#ifdef MESOSHATTER_HEX
    const bool toggle_channel = false;
    const bool gate = hex.controls.Tick(synth.banks, synth.panel.gesture, hex.touch.Tick(),
                                       hw.gate_in1.State(), hw.function_down,
                                       hw.encoder_push.RisingEdge(), hw.turn);
    const auto page = hex.controls.menu.page;
#elif defined(MESOSHATTER_COMPACT)
    const bool gate = hw.gate_in1.State();
    const bool toggle_channel = hw.encoder_push.RisingEdge();
    const auto page = hw.page;
#else
    const bool gate = hw.gate_in1.State() || hw.sw1.Pressed();
    const bool toggle_channel = hw.sw2.RisingEdge();
    const int pos = hw.sw3.Read();
    const auto page = pos == Switch3::POS_CENTER ? mesoshatter::Voice
                    : pos == Switch3::POS_UP ? mesoshatter::Tone : mesoshatter::Mod;
#endif
    float pots[8];
    for(int i = 0; i < 8; ++i)
        pots[i] = mesoshatter::Unit(hw.pot[i].Value());
    float cv[] = {60.f * hw.cv[0].Value(), 60.f * hw.cv[1].Value(),
                        hw.cv[2].Value(), hw.cv[3].Value()};
#ifdef MESOSHATTER_HEX
    const auto& axes = hex.controls.performance.axis;
    hw.seed.dac.WriteValue(DacHandle::Channel::ONE, mesoshatter::AxisDac(axes[0]));
    hw.seed.dac.WriteValue(DacHandle::Channel::TWO, mesoshatter::AxisDac(axes[1]));
#endif
    synth.Render(pots, cv, gate, toggle_channel, page, clock && !clock_high,
                 [&](int ch, int i, float y) {
#ifdef MESOSHATTER_HEX
                     y = hex.controls.Audio(y, in[ch][i]);
#endif
                     out[ch][i] = y;
                 });
    clock_high = clock;

#ifndef MESOSHATTER_COMPACT
    hw.led1.Set(0.f, gate ? 1.f : 0.f, 0.f);
    hw.led1.Update();
#endif
}
} // namespace

int main(void)
{
    hw.Init();
    // Keep the original oscillator, envelope timing and decimator at 32 kHz.
    hw.seed.SetAudioSampleRate(SaiHandle::Config::SampleRate::SAI_32KHZ);
    hw.seed.SetAudioBlockSize(mesoshatter::Instrument::frames);
    const float control_rate = hw.seed.AudioCallbackRate();
    for(auto& pot : hw.pot)
        pot.SetSampleRate(control_rate);
    for(auto& cv : hw.cv)
        cv.SetSampleRate(control_rate);

#ifdef MESOSHATTER_HEX
    hw.seed.dac.WriteValue(DacHandle::Channel::BOTH, mesoshatter::AxisDac(0));
    hex.Init(hw.seed.qspi);
    hw.seed.StartAudio(AudioCallback);
    while(true)
        hex.Service(synth.panel, synth.banks);
#else
    hw.seed.dac.WriteValue(DacHandle::Channel::BOTH, 0);
    ShowBootScreen();
    hw.seed.StartAudio(AudioCallback);
    uint32_t last_frame = System::GetNow();
    while(true)
    {
        const uint32_t now = System::GetNow();
        if(display_available && now - last_frame >= 50)
        {
            last_frame = now;
            mesoshatter::PanelState snapshot;
            {
                // Only the small snapshot copy masks IRQs, never drawing/I2C.
                ScopedIrqBlocker lock;
                snapshot = synth.panel;
            }
            mesoshatter::DrawPanel(display, Font_6x8, snapshot);
            display.Update();
        }
        System::Delay(1);
    }
#endif
}
