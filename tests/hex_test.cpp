// Host tests: no board, hardware abstraction layer or Rack SDK required.
#include "trill_hex.h"
#include "dsp/modulation.h"
#include "ui/hex_tft.h"
#include <cassert>
#include <vector>

using namespace mesoshatter;

struct I2c {
    uint8_t report[33] = {};
    uint8_t device = 5, version = 3, command = 0;
    bool disconnected = false, timeout = false;
    std::vector<std::vector<uint8_t>> writes;
    void Wait(unsigned) {}
    bool Write(uint8_t* bytes, unsigned n) {
        writes.emplace_back(bytes, bytes+n);
        command = n == 1 ? 0 : bytes[1];
        return !disconnected;
    }
    bool Read(uint8_t* bytes, unsigned n) {
        if (disconnected) return false;
        if (command) {
            assert(n == 3);
            bytes[0] = timeout ? 0 : 0xfe;
            bytes[1] = command == 255 ? device : command;
            bytes[2] = version;
        } else {
            assert(n == sizeof(report));
            std::memcpy(bytes, report, n);
        }
        return true;
    }
    void Word(int index, unsigned v) {
        report[1 + 2*index] = v >> 8;
        report[2 + 2*index] = v;
    }
};

void TestTrill() {
    I2c bus;
    using Sensor = TrillHex<I2c>;
    Sensor sensor;
    bus.device = 2;
    assert(!sensor.Init(bus) && bus.writes.size() == 1);
    bus.device = 5;
    bus.version = 2;
    assert(!sensor.Init(bus));
    bus.version = 3;
    bus.timeout = true;
    assert(!sensor.Init(bus));
    bus.timeout = false;
    bus.writes.clear();
    assert(sensor.Init(bus));
    const std::vector<std::vector<uint8_t>> expected = {
        {0,255}, {0,1,0}, {0,3,1}, {0,2,0,12}, {0,6}, {0,4,40}, {0,15,1}, {3}
    };
    assert(bus.writes == expected);
    std::memset(bus.report, 0xff, sizeof(bus.report));
    Contact c{};
    assert(sensor.Poll(bus, c) == Sensor::Result::New && !c.size);
    bus.report[0] = 0xc0; // frame 63 -> 0
    bus.Word(0, 1440);
    bus.Word(4, 2000);
    bus.Word(8, 416);
    bus.Word(12, 1900);
    assert(sensor.Poll(bus, c) == Sensor::Result::New);
    assert(c.x == -.5f && c.y == .5f && c.size == .5f);
    assert(sensor.Poll(bus, c) == Sensor::Result::Duplicate);
    TouchLatch latch;
    latch.Publish(c);
    for (int i = 0; i < 60; ++i) assert(latch.Tick().size > 0);
    assert(!latch.Tick().size);
    bus.Word(0, 960);
    bus.Word(8, 832);
    bus.Word(4, 5000);
    c = DecodeHex(bus.report);
    assert(!c.x && !c.y && c.size == 1);
    for (int i : {0, 4, 8, 12}) {
        I2c bad = bus;
        bad.Word(i, 0xffff);
        assert(!DecodeHex(bad.report).size);
    }
    bus.report[0] = 1; // lost identification after reset
    assert(sensor.Poll(bus, c) == Sensor::Result::Error);
    bus.disconnected = true;
    assert(sensor.Poll(bus, c) == Sensor::Result::Error);
    assert(!sensor.Init(bus));
}

void TestHexSides() {
    auto check = [](float x, float y, float shape, float fold, float chaos) {
        const auto v = HexSides(x, y);
        assert(std::abs(v.shape - shape) < 1e-5f);
        assert(std::abs(v.fold - fold) < 1e-5f);
        assert(std::abs(v.chaos - chaos) < 1e-5f);
    };
    check(0, 0, 0, 0, 0);
    check(.02f, -.02f, 0, 0, 0);
    for (float s : {-1.f, 1.f}) {
        check(s, 0, s, 0, 0);
        check(.5f*s, .75f*s, 0, s, 0);
        check(-.5f*s, .75f*s, 0, 0, s);
        check(0, s, 0, .5f*s, .5f*s);
        check(s, .5f*s, .5f*s, .5f*s, 0);
        check(s, -.5f*s, .5f*s, 0, -.5f*s);
        check(.52f*s, 0, .5f*s, 0, 0);
    }
    Performance p;
    Gesture g;
    for (int i = 0; i < 70; ++i) assert(p.Track({1, 0, .52f}, false, g));
    assert(g.ticks == 70 && std::abs(g.offsets.shape - .5f) < 1e-5f);
    check(p.axis[0], p.axis[1], .5f, 0, 0);
    Patch::Channel ch;
    ch.values[Shape] = .8f;
    float v[Controls];
    Modulate(ch, -.6f, .25f, 0, 0, 0, v, HexSides(p.axis[0], p.axis[1]));
    assert(std::abs(v[Shape] - .7f) < 1e-5f && v[Fold] == .25f);
    assert(ch.values[Shape] == .8f);
    for (int i = 0; i < 70; ++i) assert(p.Track({}, true, g));
    assert(!g.ticks);
    check(p.axis[0], p.axis[1], 0, 0, 0);
}

void TestPerformance() {
    assert(AxisDac(-1) == 0 && AxisDac(0) == 2048 && AxisDac(1) == 4095);
    Performance p;
    Gesture g;
    for (int i = 0; i < 70; ++i) assert(p.Track({1,-1,.5f}, false, g));
    assert(AxisDac(p.axis[0]) == 3071 && AxisDac(p.axis[1]) == 1024);
    for (int i = 0; i < 70; ++i) assert(!p.Track({}, false, g));
    assert(g.x == 0 && g.y == 0 && p.Track({}, true, g));
    HexControls controls;
    assert(controls.Push(false, true) && !controls.ring);
    assert(controls.Audio(.6f, 0) == .6f);
    assert(!controls.Push(true, true) && controls.ring);
    assert(controls.Audio(.6f, 0) == 0);
    assert(std::abs(controls.Audio(.5f, -.5f/1.8f) - .5f) < .00001f);
    assert(controls.Audio(.9f, 1) == -1);
    assert(!controls.Push(true, false) && controls.ring);
    assert(!controls.Push(true, true) && !controls.ring);
}

// Reconstruct the display RAM from ST7789 commands, not from the backbuffer.
struct Spi {
    uint16_t pixels[240][240] = {};
    int x = 0, end = 0, row = 0, rows = 0, bytes = 0;
    bool on = false, fail = false;
    void Wait(unsigned) {}
    bool Command(uint8_t code, uint8_t* data = nullptr, unsigned n = 0) {
        if (fail) return false;
        switch (code) {
            case 0x3a: assert(n == 1 && *data == 0x55); break;
            case 0x36: assert(n == 1 && *data == 0xc0); break;
            case 0x2a:
                assert(n == 4 && !data[0] && !data[2]);
                x = data[1];
                end = data[3];
                assert(end < 240 && end >= x);
                break;
            case 0x2b:
                assert(n == 4 && data[0] == data[2] && data[1] == data[3]);
                row = 256*data[0] + data[1] - 80;
                assert(row >= 0 && row < 240);
                break;
            case 0x2c:
                assert(int(n) == 2*(end-x+1));
                std::memcpy(pixels[row]+x, data, n);
                ++rows;
                bytes += n;
                break;
            case 0x29: assert(bytes == 115200); on = true; break;
        }
        return true;
    }
};

void TestTft() {
    static HexTft screen;
    static Spi spi;
    static TftCanvas reference;
    assert(screen.Init(spi) && !spi.on);
    PanelState panel;
    auto frame = [&](bool ring) {
        spi.bytes = spi.rows = 0;
        screen.Draw(panel, ring);
        while (screen.Busy()) {
            int before = spi.rows;
            assert(screen.Update(spi));
            assert(spi.rows <= before + 1);
        }
        DrawColorPanel(reference, panel, ring);
        assert(!std::memcmp(reference.pixels, spi.pixels, sizeof(spi.pixels)));
    };
    frame(false);
    assert(spi.on && spi.rows == 240);
    assert(TftCanvas::Color(0xff0000) == 0x00f8);
    assert(spi.pixels[0][0] == TftCanvas::Color(0x040f18));
    frame(false);
    assert(spi.bytes == 0);
    panel.gate = true;
    frame(false);
    assert(spi.bytes == 8*8*2);
    panel.pitch = -48;
    panel.scope_head = 79;
    panel.scope[0][79] = 9;
    panel.scope[0][0] = -9;
    frame(false);
    assert(spi.bytes > 0 && spi.bytes < 115200);
    for (auto page : {Tone, Mod, Voice}) {
        panel.page = page;
        panel.selected_channel = 1;
        panel.pitch = 48;
        panel.clockPeriod = 10;
        for (int i = 0; i < 8; ++i) {
            panel.controls[i] = panel.knobs[i] = 1;
            panel.pickup[i] = true;
        }
        frame(true);
    }
    panel.gesture = {.5f, .75f, HexSides(.5f, .75f), 1};
    frame(true);
    assert(spi.bytes > 0 && reference.count <= 80);
    panel.gesture.ticks = 400;
    frame(true);
    assert(spi.bytes > 0 && spi.bytes < 115200);
    panel.gesture = {};
    frame(true);
    assert(spi.bytes > 0);
    spi.fail = true;
    screen.Draw(panel, false);
    assert(!screen.Update(spi));
}

int main() {
    TestTrill();
    TestHexSides();
    TestPerformance();
    TestTft();
    std::puts("PASS: Hex protocol, stale contact, modulation, DAC, ring, ST7789 and dirty rows");
}
