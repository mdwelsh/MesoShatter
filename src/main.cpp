#include "eurorack_devkit.h"
#include "dsp/pendulum_voice.h"
#include "dsp/adsr_envelope.h"
#include "dsp/channel_settings.h"
#include "dev/oled_sh1106.h"
#include "util/scopedirqblocker.h"
#include "ui/parameter_panel.h"

using namespace daisy;
using namespace daisy::eurorack_devkit;

namespace
{
Hardware hw;
mesoshatter::PendulumVoice voices[2];
mesoshatter::AdsrEnvelope envelope;
mesoshatter::ChannelSettings channel_settings;
mesoshatter::PanelState panel;
unsigned scope_divider = 0;
bool display_available = false;

// Send an entire page in one transaction instead of one transaction per pixel
// byte. A frame takes about 25 ms at 400 kHz; audio IRQs stay enabled throughout.
class PanelTransport
{
  public:
    using Config = SSD130xI2CTransport::Config;
    void Init(const Config& config)
    {
        address_ = config.i2c_address;
        if(bus_.Init(config.i2c_config) != I2CHandle::Result::OK)
            display_available = false;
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
           && bus_.TransmitBlocking(address_, data, size, 20)
                  != I2CHandle::Result::OK)
            display_available = false;
    }
    I2CHandle bus_;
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

    // Reclaim LED2/SW4 pins after hw.Init(). Probe both common addresses so
    // an absent display does not cause the driver's long transfer timeouts.
    I2CHandle bus;
    if(bus.Init(transport.i2c_config) != I2CHandle::Result::OK)
        return;
    System::Delay(100); // Allow the OLED's power supply to settle.
    uint8_t nop[] = {0x00, 0xE3}; // Command control byte, SH1106 NOP.
    transport.i2c_address = 0x3C;
    if(bus.TransmitBlocking(transport.i2c_address, nop, sizeof(nop), 10)
       != I2CHandle::Result::OK)
    {
        transport.i2c_address = 0x3D;
        if(bus.TransmitBlocking(transport.i2c_address, nop, sizeof(nop), 10)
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
    display.WriteString("Pendulate", Font_7x10, true);
    display.SetCursor(10, 46);
    display.WriteString("LIVE CONTROL", Font_6x8, true);
    display.Update();
}

float Clamp(float value, float low = 0.f, float high = 1.f)
{
    return std::max(low, std::min(value, high));
}

void AudioCallback(AudioHandle::InputBuffer,
                   AudioHandle::OutputBuffer out,
                   size_t size)
{
    hw.UpdateAllControls();
    const bool gate = hw.gate_in1.State() || hw.sw1.Pressed();
    panel.gate = gate;
    for(int i = 0; i < 4; ++i)
        panel.controls[i] = Clamp(hw.pot[i].Value());
    float timbre_knobs[4];
    for(int i = 0; i < 4; ++i)
        timbre_knobs[i] = Clamp(hw.pot[i + 4].Value());
    channel_settings.Update(timbre_knobs, hw.sw2.RisingEdge());
    const unsigned selected = channel_settings.Selected();
    panel.selected_channel = selected;
    for(int i = 0; i < 4; ++i)
    {
        panel.knobs[i] = timbre_knobs[i];
        panel.pickup[i] = !channel_settings.Acquired(i);
    }
    const auto& p = panel.controls;
    envelope.Configure(gate, p[0], p[1], p[2], p[3]);
    for(unsigned channel = 0; channel < 2; ++channel)
    {
        // CV1 keys L and CV2 keys R. Bipolar CV reads +/-1 for +/-5 V;
        // one volt adds twelve semitones, with a C0-C8 pitch limit.
        const float pitch = Clamp(hw.cv[channel].Value() * 60.f, -48.f, 48.f);
        if(channel == selected)
            panel.pitch = pitch;
        float timbre[4];
        for(int i = 0; i < 4; ++i)
        {
            // CV3/4 retain Shape/Fold modulation for both channels.
            // CV2 is dedicated to R pitch; Chaos is now knob-only.
            const float modulation = (i == 1 || i == 2) ? hw.cv[i + 1].Value() : 0.f;
            timbre[i] = Clamp(channel_settings.Value(channel, i) + modulation);
            if(channel == selected)
                panel.controls[i + 4] = timbre[i];
        }
        voices[channel].Configure(pitch, timbre[0], timbre[1], timbre[2], timbre[3]);
    }

    for(size_t i = 0; i < size; ++i)
    {
        const float gain = envelope.Next();
        for(unsigned channel = 0; channel < 2; ++channel)
            out[channel][i] = Clamp(voices[channel].Next(gain), -1.f, 1.f);
        if(++scope_divider == 8)
        {
            scope_divider = 0;
            // Keep both histories current so selecting a channel swaps the
            // complete trace immediately, without mixing L and R samples.
            for(unsigned channel = 0; channel < 2; ++channel)
                panel.scope[channel][panel.scope_head]
                    = static_cast<int8_t>(out[channel][i] * 9.f);
            panel.scope_head = (panel.scope_head + 1) % 80;
        }
    }
    panel.envelope = envelope.Level();

    hw.led1.Set(0.f, gate ? 1.f : 0.f, 0.f);
    hw.led1.Update();
    // LED2 shares D11 with OLED SCL; never drive it as a GPIO here.
}
} // namespace

int main(void)
{
    hw.Init();
    // Keep the original oscillator, envelope timing and decimator at 32 kHz.
    hw.seed.SetAudioSampleRate(SaiHandle::Config::SampleRate::SAI_32KHZ);
    hw.seed.SetAudioBlockSize(32);
    const float control_rate = hw.seed.AudioCallbackRate();
    for(auto& pot : hw.pot)
        pot.SetSampleRate(control_rate);
    for(auto& cv : hw.cv)
        cv.SetSampleRate(control_rate);

    for(auto& voice : voices)
        voice.Reset();
    envelope.Reset();
    hw.SetDacOut(DacHandle::Channel::BOTH, 0);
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
                snapshot = panel;
            }
            mesoshatter::DrawPanel(display, Font_6x8, snapshot);
            display.Update();
        }
        System::Delay(1);
    }
}
