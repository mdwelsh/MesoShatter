#pragma once

#include "hex_controls.h"

namespace mesoshatter {
// Trill datasheet v1.3 §7. All transactions, retries and waits run in the
// foreground. Bus supplies 7-bit address I/O and millisecond delays.
template <class Bus>
class TrillHex {
  public:
    bool Init(Bus& bus) {
        lastFrame_ = -1;
        // Identify first. Never send configuration to another model.
        uint8_t id[] = {0, 0xff};
        uint8_t mode[] = {0, 1, 0};     // centroid
        uint8_t divider[] = {0, 3, 1};
        uint8_t scan[] = {0, 2, 0, 12}; // normal speed, 12 bits
        uint8_t baseline[] = {0, 6};
        uint8_t noise[] = {0, 4, 40};
        uint8_t trigger[] = {0, 15, 1}; // each I2C read requests next scan
        uint8_t offset = 3;
        return Command(bus, id) && Command(bus, mode) && Command(bus, divider)
            && Command(bus, scan) && Command(bus, baseline) && Command(bus, noise)
            && Command(bus, trigger) && bus.Write(&offset, 1);
    }

    // A read does not advance Trill's stored offset. Only a fresh frame
    // can renew the touch latch; duplicate frames expire automatically.
    enum class Result { New, Duplicate, Error };
    Result Poll(Bus& bus, Contact& touch) {
        uint8_t report[33];
        if (!bus.Read(report, sizeof(report)) || !(report[0] & 0x80))
            return Result::Error;
        const int frame = report[0] & 63;
        if (frame == lastFrame_) return Result::Duplicate;
        lastFrame_ = frame;
        touch = DecodeHex(report);
        return Result::New;
    }

  private:
    int lastFrame_ = -1;
    template <unsigned N>
    bool Command(Bus& bus, uint8_t (&bytes)[N]) {
        if (!bus.Write(bytes, N)) return false;
        for (int retry = 0; retry < 10; ++retry) {
            bus.Wait(5);
            uint8_t ack[3];
            if (!bus.Read(ack, 3) || ack[0] != 0xfe) continue;
            if (bytes[1] == 0xff) return ack[1] == 5 && ack[2] >= 3;
            if (ack[1] == bytes[1]) return true;
        }
        return false;
    }
};
} // namespace mesoshatter
