#pragma once
#include "hex_factory.h"
#include "hex_storage.h"
#include "navigation.h"
#include <cstdio>
#include <cstring>

namespace mesoshatter {
// Owned by the control tick. The foreground takes a snapshot for the screen
// and services one pending flash request at a time with interrupts enabled.
struct HexMenu {
    enum Screen { Closed, Root, Groups, Sounds, User, Save, Confirm, Name } screen = Closed;
    enum Action { Idle, LoadFactory, LoadUser, WriteNew, Replace } pending = Idle;
    Page page = Voice;
    uint32_t occupied = 0;
    SoundName names[HexStorage::slots], edit;
    // Index zero saves; turn backwards for delete/cancel.
    static const char* Letters() { return "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -"; }
    unsigned row = 0, group = 0, slot = 0;
    const char* notice = nullptr;
    unsigned remaining = 0;
    bool Used(unsigned n) const { return occupied & (1u << n); }
    unsigned Count() const {
        switch (screen) {
            case Root: case Sounds: return 4;
            case Groups: return 7;
            case User: case Save: return HexStorage::slots + 1;
            case Name: return std::strlen(Letters()) + 3;
            default: return 2;
        }
    }
    void Show(Screen next, unsigned index = 0) { screen = next; row = index; }
    void Back() {
        if (pending != Idle) return;
        switch (screen) {
            case Closed: break;
            case Root: Show(Closed); break;
            case Groups: Show(Root); break;
            case Sounds: Show(Groups, group); break;
            case User: Show(Root, 1); break;
            case Save: Show(Root, 2); break;
            case Name: Show(Save, slot); break;
            case Confirm: Show(Name); break;
        }
    }
    void Tick(int turn, bool press) {
        if (pending != Idle) return;
        if (remaining) --remaining;
        if (screen == Closed) {
            if (press) { Show(Root); remaining = 0; }
            else if (turn) page = TurnPage(page, turn);
            return;
        }
        if (turn) row = (int(row) + int(Count()) + turn) % int(Count());
        if (!press) return;
        if (screen == Name) {
            const unsigned n = std::strlen(edit.text);
            if (row == 0) {
                if (Used(slot)) Show(Confirm);
                else pending = WriteNew;
            } else if (row == Count()-1) {
                Show(Save, slot);
            } else if (row == Count()-2) {
                if (n) edit.text[n-1] = 0;
            } else if (n < 12) {
                edit.text[n] = Letters()[row-1];
                edit.text[n+1] = 0;
                if (n == 11) row = 0;
            }
            return;
        }
        if (row == Count()-1 && screen != Confirm) {
            Back();
            return;
        }
        switch (screen) {
            case Root:
                if (row == 0) Show(Groups);
                else if (row == 1) Show(User);
                else {
                    Show(Save);
                    while (row < HexStorage::slots && Used(row)) ++row;
                    if (row == HexStorage::slots) row = 0;
                }
                break;
            case Groups: group = row; Show(Sounds); break;
            case Sounds: pending = LoadFactory; break;
            case User: if (Used(row)) { slot = row; pending = LoadUser; } break;
            case Save:
                slot = row;
                edit = names[slot];
                Show(Name);
                break;
            case Confirm:
                if (row == 0) Show(Save, slot);
                else pending = Replace;
                break;
            default: break;
        }
    }
    void Complete(bool ok) {
        if (ok && (pending == WriteNew || pending == Replace)) {
            occupied |= 1u << slot;
            names[slot] = edit;
        }
        notice = !ok ? "FLASH ERROR" : pending == LoadFactory ? factory::names[group*3+row]
               : pending == LoadUser ? "LOADED" : "SAVED";
        remaining = 1400;
        pending = Idle;
        Show(Closed);
    }
    template<class Canvas>
    void Draw(Canvas& d) const {
        constexpr uint32_t dark = 0x040f18, mint = 0x5ff2cc, ink = 0xecf8ff, orange = 0xff8d63;
        static const char* const titles[] = {"", "PRESETS", "FACTORY", "", "USER", "SAVE AS", "REPLACE?"};
        static const char* const root[] = {"Factory", "User", "Save as new", "Exit"};
        char buf[24];
        if (screen == Closed) {
            if (remaining) {
                d.Rect(0, 0, 240, 38, dark);
                d.Label(120, 19, notice, 20, mint);
            }
            return;
        }
        d.Rect(0, 0, 240, 240, dark);
        if (screen == Name) {
            std::snprintf(buf, sizeof(buf), "NAME / USER %02u", slot+1);
            d.Label(120, 22, buf, 20, mint);
            d.Label(120, 72, edit.text[0] ? edit.text : "(number only)", 20, ink);
            d.Rect(32, 105, 176, 36, mint);
            buf[0] = row && row < Count()-2 ? Letters()[row-1] : 0;
            buf[1] = 0;
            const char* key = !row ? "SAVE" : row == Count()-1 ? "CANCEL" :
                              row == Count()-2 ? "DELETE" : buf[0] == ' ' ? "SPACE" : buf;
            d.Label(120, 123, key, 20, dark);
            d.Label(120, 175, "TURN / ADD", 18, ink);
            d.Label(120, 209, "SAVE @ START", 18, orange);
            return;
        }
        d.Label(85, 21, screen == Sounds ? factory::groups[group] : titles[screen], 20, mint);
        std::snprintf(buf, sizeof(buf), "%u/%u", row+1, Count());
        d.Label(200, 21, buf, 20, orange);
        unsigned first = std::max(0, std::min(int(row)-2, int(Count())-5));
        for (unsigned i = first; i < Count() && i < first+5; ++i) {
            const char* name = "Back";
            if (screen == Root) name = root[i];
            else if (screen == Confirm) {
                std::snprintf(buf, sizeof(buf), "Replace User %02u", slot+1);
                name = i ? buf : "Cancel";
            } else if (i+1 != Count()) {
                if (screen == Groups) name = factory::groups[i];
                else if (screen == Sounds) name = factory::names[group*3+i];
                else {
                    const char* title = Used(i) ? (names[i].text[0] ? names[i].text : "User") : "(empty)";
                    std::snprintf(buf, sizeof(buf), "%02u  %s", i+1, title);
                    name = buf;
                }
            }
            const int y = 60 + (i-first)*34;
            if (i == row) d.Rect(0,y-16,240,32,mint);
            d.Label(120,y,name,20,i == row ? dark : ink);
        }
        d.Label(120,225,"TURN / CLICK",18,orange);
    }
};
} // namespace mesoshatter
