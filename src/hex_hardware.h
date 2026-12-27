#pragma once

#include "daisy_seed.h"
#include "util/scopedirqblocker.h"
#include "trill_hex.h"
#include "ui/hex_tft.h"

namespace mesoshatter {
class TftBus {
  public:
    bool Init() {
        using namespace daisy;
        cs_.Init(seed::D3, GPIO::Mode::OUTPUT);
        cs_.Write(true);
        dc_.Init(seed::D4, GPIO::Mode::OUTPUT);
        using Config = SpiHandle::Config;
        Config cfg;
        cfg.periph = Config::Peripheral::SPI_3;
        cfg.mode = Config::Mode::MASTER;
        cfg.direction = Config::Direction::TWO_LINES_TX_ONLY;
        cfg.nss = Config::NSS::SOFT;
        cfg.pin_config.sclk = seed::D2;
        cfg.pin_config.mosi = seed::D6;
        cfg.baud_prescaler = Config::BaudPrescaler::PS_8; // PLL2P 25 MHz / 8
        return spi_.Init(cfg) == SpiHandle::Result::OK;
    }
    void Wait(unsigned ms) { daisy::System::Delay(ms); }
    bool Command(uint8_t code, uint8_t* data = nullptr, unsigned n = 0) {
        using Result = daisy::SpiHandle::Result;
        dc_.Write(false);
        cs_.Write(false);
        bool ok = spi_.BlockingTransmit(&code, 1, 5) == Result::OK;
        if (ok && n) {
            dc_.Write(true);
            ok = spi_.BlockingTransmit(data, n, 8) == Result::OK;
        }
        cs_.Write(true);
        return ok;
    }
  private:
    daisy::SpiHandle spi_;
    daisy::GPIO cs_, dc_;
};

class TrillBus {
  public:
    bool Init() {
        using namespace daisy;
        using Config = I2CHandle::Config;
        Config cfg;
        cfg.periph = Config::Peripheral::I2C_1;
        cfg.mode = Config::Mode::I2C_MASTER;
        cfg.speed = Config::Speed::I2C_100KHZ;
        cfg.pin_config.scl = seed::D11;
        cfg.pin_config.sda = seed::D12;
        return bus_.Init(cfg) == I2CHandle::Result::OK;
    }
    void Wait(unsigned ms) { daisy::System::Delay(ms); }
    bool Write(uint8_t* data, unsigned n) {
        return bus_.TransmitBlocking(0x40, data, n, 8) == daisy::I2CHandle::Result::OK;
    }
    bool Read(uint8_t* data, unsigned n) {
        return bus_.ReceiveBlocking(0x40, data, n, 8) == daisy::I2CHandle::Result::OK;
    }
  private:
    daisy::I2CHandle bus_;
};

// Static storage: the two display buffers belong in AXI SRAM, not on the stack.
class HexHardware {
  public:
    HexControls controls;
    Performance performance;
    TouchLatch touch;

    void Init() {
        display_ = spi_.Init() && tft_.Init(spi_);
        i2cReady_ = i2c_.Init();
        sensor_ = i2cReady_ && trill_.Init(i2c_);
        lastRead_ = daisy::System::GetNow();
    }

    // Main loop only. At 100 kHz a touch report takes ~3 ms. Service it
    // between rows, even during a cold repaint or a complete page change.
    void Service(const PanelState& panel) {
        using namespace daisy;
        const uint32_t now = System::GetNow();
        if (i2cReady_ && now - lastRead_ >= (sensor_ ? 10u : 1000u)) {
            lastRead_ = now;
            if (!sensor_) {
                sensor_ = trill_.Init(i2c_);
            } else {
                Contact c{};
                const auto result = trill_.Poll(i2c_, c);
                if (result == Sensor::Result::Error) sensor_ = false;
                if (result != Sensor::Result::Duplicate) {
                    ScopedIrqBlocker lock;
                    touch.Publish(c);
                }
            }
        }
        if (display_ && !tft_.Busy() && now - lastDraw_ >= 50) {
            lastDraw_ = now;
            PanelState copy;
            bool ring;
            {
                ScopedIrqBlocker lock;
                copy = panel;
                ring = controls.ring;
            }
            tft_.Draw(copy, ring);
        }
        if (display_ && tft_.Busy())
            display_ = tft_.Update(spi_);
        else
            System::Delay(1);
    }
  private:
    using Sensor = TrillHex<TrillBus>;
    TrillBus i2c_;
    Sensor trill_;
    TftBus spi_;
    HexTft tft_;
    bool display_ = false, sensor_ = false, i2cReady_ = false;
    uint32_t lastRead_ = 0, lastDraw_ = 0;
};
} // namespace mesoshatter
