#pragma once
#include "parameter_panel.h"

namespace mesoshatter {
namespace hexview {
constexpr uint32_t mint = 0x50ffcb, coral = 0xff8761, violet = 0xc39aff;
constexpr uint32_t colors[] = {mint, coral, violet};
// Clockwise from the top vertex: fold+, shape+, chaos-, fold-, shape-, chaos+.
inline float Side(const VoiceOffsets& v, int side) {
    const float amounts[] = {v.fold, v.shape, -v.chaos, -v.fold, -v.shape, v.chaos};
    return std::max(0.f, amounts[side]);
}
constexpr const char* names[] = {"FLD+", "SHP+", "CHA-", "FLD-", "SHP-", "CHA+"};
constexpr int axis[] = {1, 0, 2, 1, 0, 2};
constexpr float vx[] = {0, 1, 1, 0, -1, -1, 0};
constexpr float vy[] = {-1, -.5f, .5f, 1, .5f, -.5f, -1};

// Only called by the display thread. All traces fit in the TFT's 80-point buffer.
template<class Canvas>
void Draw(Canvas& d, const PanelState& p) {
    const auto& g = p.gesture;
    const auto& v = g.offsets;
    constexpr float cx = 120, cy = 96, w = 74, h = 85;
    constexpr uint32_t white = 0xedfcff, dim = 0x214352;
    const float fx = cx + w*g.x, fy = cy - h*g.y;
    const float phase = g.ticks * (6.2831853f / 4096.f);
    // A twisting wireframe tunnel converges on the playing position. The outer
    // hex stays still so the six signed directions always align with the pad.
    for (int i = 0; i < 6; ++i) {
        d.BeginTrace();
        d.Point(cx + w*vx[i], cy + h*vy[i]);
        d.Point(fx, fy);
        d.EndTrace(0x102936);
    }
    for (int k = 0; k < 6; ++k) {
        const float t = (k + (g.ticks % 512) / 512.f) / 6.f;
        const float twist = .42f * std::sin(phase*2 - 5*t) * (1-t);
        const float a = std::cos(twist), b = std::sin(twist);
        d.BeginTrace();
        for (int i = 0; i <= 6; ++i) {
            float x = w * vx[i], y = h * vy[i];
            d.Point(fx + t*(cx-fx + a*x-b*y), fy + t*(cy-fy + b*x+a*y));
        }
        d.EndTrace(k < 2 ? 0x123142 : k < 5 ? 0x1d4659 : 0x20566a);
    }
    // Wrap both live pre-ring waveforms around the moving focus. Modulation
    // bends the loops even when the incoming signal is quiet or very low.
    for (int ch = 1; ch >= 0; --ch) {
        const float spin = (ch ? -phase : phase) + v.chaos;
        d.BeginTrace();
        for (int i = 0; i <= 72; ++i) {
            const float t = i * (6.2831853f / 72.f);
            const int sample = (p.scope_head + (i % 72)*80/72) % 80;
            const float wave = p.scope[ch][sample];
            const float r = 33 + 9*ch + 1.45f*wave + (6 + 5*v.fold)*std::sin(3*t+spin)
                            + (4 + 3*v.shape)*std::cos(6*t-spin);
            d.Point(cx + .42f*(fx-cx) + r*std::cos(t+spin),
                    cy + .42f*(fy-cy) + r*std::sin(t+spin));
        }
        d.EndTrace(ch ? coral : mint);
    }
    for (int i = 0; i < 6; ++i) {
        float x = (vx[i]+vx[i+1])*.5f, y = (vy[i]+vy[i+1])*.5f;
        float level = Side(v, i);
        uint32_t color = colors[axis[i]];
        d.BeginTrace();
        d.Point(cx + w*vx[i], cy + h*vy[i]);
        d.Point(cx + w*vx[i+1], cy + h*vy[i+1]);
        d.EndTrace(level > .01f ? color : dim);
        d.Label(cx + x*(y ? 138 : 93), cy + y*98, names[i], 17, level > .01f ? white : color);
    }
    // Crosshair and signed meters share the normal dirty-row renderer.
    const int x = int(fx+.5f), y = int(fy+.5f);
    d.Rect(x-6,y-6,13,13,0x061320);
    d.Rect(x-8,y-1,17,3,white);
    d.Rect(x-1,y-8,3,17,white);
    d.Rect(x-2,y-2,5,5,violet);
    const float depth[] = {v.shape, v.fold, v.chaos};
    const char* const tags[] = {"SHP", "FLD", "CHA"};
    for (int i=0; i<3; ++i) {
        const int center = 40 + i*80;
        const float end = 33*depth[i];
        d.Label(center, 207, tags[i], 18, colors[i]);
        d.Rect(center-33, 222, 66, 6, dim);
        d.Rect(center+std::min(0.f,end), 222, std::abs(end), 6, colors[i]);
        d.Rect(center-1, 219, 2, 12, white);
    }
}
} // namespace hexview
} // namespace mesoshatter
