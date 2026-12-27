#pragma once
#include "dsp/channel_settings.h"
#include <cstdint>
#include <cstring>
#include <type_traits>

namespace mesoshatter {
// Two pages per generation: program the checksum last, and never erase
// the most recent verified copy. Names use up to 12 characters plus NUL.
struct SoundName { char text[16] = {}; };
struct Sound {
    Patch patch;
    uint8_t mode = 0;
    Page page = Voice;
    SoundName name;
};

struct HexStorage {
    static constexpr unsigned slots = 32, sector = 4096;
    static constexpr uint32_t base = 0x800000 - 2*sector*slots; // Seed3 QSPI tail
    struct Record {
        uint32_t magic, sequence, settings;
        Patch patch;
        SoundName name;
        uint32_t check;
    };
    static_assert(sizeof(Record) == 272 && std::is_trivially_copyable<Record>::value,
                  "Change the format version if Patch changes");
    static uint32_t Check(const Record& r) {
        uint32_t sum = 2166136261u;
        const auto* bytes = reinterpret_cast<const uint8_t*>(&r);
        for (unsigned i = 0; i < sizeof(r)-4; ++i) sum = (sum ^ bytes[i]) * 16777619u;
        return sum;
    }
    static bool Valid(const Record& r, unsigned slot) {
        return r.magic == 0x4d530100u + slot && r.sequence && r.settings < 9
            && !r.name.text[12] && r.check == Check(r);
    }
    template<class Flash>
    static int Read(Flash& flash, unsigned slot, Record (&copies)[2]) {
        int best = -1;
        for (int i = 0; i < 2; ++i) {
            std::memcpy(&copies[i], flash.Data(base + (2*slot+i)*sector), sizeof(Record));
            if (Valid(copies[i], slot) && (best < 0 || copies[i].sequence > copies[best].sequence)) best = i;
        }
        return best;
    }
    template<class Flash>
    static bool Load(Flash& flash, unsigned slot, Sound& sound) {
        if (slot >= slots || !flash.Ready()) return false;
        Record copies[2];
        int i = Read(flash, slot, copies);
        if (i < 0) return false;
        sound.patch = copies[i].patch;
        sound.mode = copies[i].settings % 3;
        sound.page = Page(copies[i].settings / 3);
        sound.name = copies[i].name;
        return true;
    }
    template<class Flash>
    static bool Save(Flash& flash, unsigned slot, const Sound& sound, bool replace) {
        if (slot >= slots || !flash.Ready()) return false;
        Record copies[2];
        int best = Read(flash, slot, copies);
        if (replace != (best >= 0)) return false;
        const int dest = best == 0 ? 1 : 0;
        const uint32_t addr = base + (2*slot+dest)*sector;
        const auto* data = flash.Data(addr);
        // Do not erase unrelated flash contents, even inside the reserved area.
        // A failed program can leave a correct slot header but no checksum.
        // Allow an explicit retry to reclaim that generation, not the good one.
        const bool ours = copies[dest].magic == 0x4d530100u + slot;
        for (unsigned i = ours ? sizeof(Record) : 0; i < sector; ++i)
            if (data[i] != 0xff) return false;
        if (ours && !flash.Erase(addr)) return false;
        auto& r = copies[dest];
        r.magic = 0x4d530100u + slot;
        r.sequence = best < 0 ? 1 : copies[best].sequence + 1;
        r.settings = 3u*unsigned(sound.page) + sound.mode;
        r.patch = sound.patch;
        r.name = sound.name;
        r.check = Check(r);
        auto* bytes = reinterpret_cast<uint8_t*>(&r);
        return flash.Program(addr, bytes, 256) && flash.Program(addr+256, bytes+256, sizeof(r)-256)
            && std::memcmp(&r, flash.Data(addr), sizeof(r)) == 0;
    }
};
} // namespace mesoshatter
