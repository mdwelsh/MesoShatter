#pragma once
#include "dev/oled_sh1106.h"
#include "util/scopedirqblocker.h"
#include "instrument.h"

// Private to the board entry point; screen transfers never run in the audio IRQ.
namespace { namespace oled {
using namespace daisy;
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
    display.WriteString("MesoSphere", Font_7x10, true);
    display.SetCursor(10, 28);
    display.WriteString("DUAL CHAOS", Font_7x10, true);
    display.SetCursor(10, 46);
    display.WriteString("LIVE CONTROL", Font_6x8, true);
    display.Update();
}

void Service(const mesosphere::Instrument& synth)
{
    uint32_t last_frame = System::GetNow();
    while(true)
    {
        const uint32_t now = System::GetNow();
        if(display_available && now - last_frame >= 50)
        {
            last_frame = now;
            mesosphere::PanelState snapshot;
            {
                // Only the small snapshot copy masks IRQs, never drawing/I2C.
                ScopedIrqBlocker lock;
                snapshot = synth.panel;
            }
            mesosphere::DrawPanel(display, Font_6x8, snapshot);
            display.Update();
        }
        System::Delay(1);
    }
}
} } // namespace oled
