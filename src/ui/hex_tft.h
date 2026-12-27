#pragma once

#include <cstring>
#include "color_panel.h"
#include "../hex_menu.h"
#include "util/oled_fonts.h"

namespace mesoshatter {
// Pixels are in SPI wire order so a row can be sent without conversion.
struct TftCanvas {
    static constexpr int width = 240;
    uint16_t pixels[width][width];
    int traceX[80], traceY[80], count;

    static uint16_t Color(uint32_t rgb) {
        const uint16_t value = ((rgb >> 8) & 0xf800) | ((rgb >> 5) & 0x7e0)
                             | ((rgb >> 3) & 0x1f);
        return uint16_t((value << 8) | (value >> 8)); // little-endian STM32
    }
    void Rect(int x, int y, int w, int h, uint32_t rgb) {
        const int left = std::max(x, 0), right = std::min(x + w, int(width));
        if (left >= right) return;
        const auto color = Color(rgb);
        for (int row = std::max(0, y); row < y+h && row < width; ++row)
            std::fill(pixels[row]+left, pixels[row]+right, color);
    }
    void Label(int x, int y, const char* s, int height, uint32_t rgb) {
        const auto& font = Font_6x8;
        const int scale = height < 16 ? 1 : 2;
        const int advance = scale * font.FontWidth;
        x -= int(std::strlen(s)) * advance / 2;
        y -= scale * font.FontHeight / 2;
        for (; *s; ++s, x += advance) {
            if (*s < 32 || *s > 126) continue;
            const auto* glyph = font.data + (*s - 32) * font.FontHeight;
            for (int j = 0; j < font.FontHeight; ++j)
                for (int i = 0; i < font.FontWidth; ++i)
                    if (glyph[j] & (0x8000 >> i))
                        Rect(x + i*scale, y + j*scale, scale, scale, rgb);
        }
    }
    void BeginTrace() { count = 0; }
    void Point(int x, int y) {
        traceX[count] = x;
        traceY[count++] = y;
    }
    void EndTrace(uint32_t rgb) {
        for (int i = 1; i < count; ++i) {
            const int dx = traceX[i] - traceX[i-1], dy = traceY[i] - traceY[i-1];
            const int n = std::max(1, std::max(std::abs(dx), std::abs(dy)));
            for (int j = 0; j <= n; ++j)
                Rect(traceX[i-1]+j*dx/n-1, traceY[i-1]+j*dy/n-1, 3, 3, rgb);
        }
    }
};

// Adafruit 4313 EYESPI, JP1 at top. Software reset (RST not wired).
// Alternate complete frames, but submit at most one changed row per call
// so a 115200-byte repaint never delays the next touch read by a frame.
class HexTft {
  public:
    template <class Bus>
    bool Init(Bus& bus) {
        first_ = true;
        row_ = 240;
        if (!bus.Command(0x01)) return false; // SWRESET
        bus.Wait(150);
        if (!bus.Command(0x11)) return false; // SLPOUT
        bus.Wait(120);
        uint8_t rgb565 = 0x55, orientation = 0xc0; // MX | MY, rows 80..319
        if (!bus.Command(0x3a, &rgb565, 1) || !bus.Command(0x36, &orientation, 1)
            || !bus.Command(0x21) || !bus.Command(0x13)) return false; // INVON, NORON
        bus.Wait(10);
        return true;
    }

    bool Busy() const { return row_ < 240; }
    void Draw(const PanelState& panel, bool ring, const HexMenu* menu = nullptr) {
        active_ ^= 1;
        if (!menu || menu->screen == HexMenu::Closed) DrawColorPanel(frame_[active_], panel, ring);
        if (menu) menu->Draw(frame_[active_]);
        row_ = 0;
    }

    template <class Bus>
    bool Update(Bus& bus) {
        while (Busy()) {
            int y = row_++;
            auto* now = frame_[active_].pixels[y];
            auto* old = frame_[1-active_].pixels[y];
            int left = 0, right = 239;
            if (!first_) {
                while (left < 240 && now[left] == old[left]) ++left;
                if (left == 240) continue;
                while (now[right] == old[right]) --right;
            }
            uint8_t cols[] = {0, uint8_t(left), 0, uint8_t(right)};
            const int row = 80 + y;
            uint8_t rows[] = {uint8_t(row >> 8), uint8_t(row), uint8_t(row >> 8), uint8_t(row)};
            if (!bus.Command(0x2a, cols, 4) || !bus.Command(0x2b, rows, 4)
                || !bus.Command(0x2c, reinterpret_cast<uint8_t*>(now + left), 2*(right-left+1)))
                return false;
            if (first_ && !Busy()) {
                first_ = false;
                return bus.Command(0x29); // DISPON only after every pixel initialized
            }
            break;
        }
        return true;
    }
  private:
    TftCanvas frame_[2];
    int row_ = 240, active_ = 0;
    bool first_ = true;
};
} // namespace mesoshatter
