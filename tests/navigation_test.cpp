// c++ -std=c++14 -Wall -Wextra -Isrc tests/navigation_test.cpp -o /tmp/navigation-test
#include "navigation.h"
#include <cassert>
#include <cstdio>
#include <initializer_list>

int main()
{
    using namespace mesoshatter;
    DetentDecoder decoder;
    auto count = [&](std::initializer_list<unsigned> samples) {
        int steps = 0;
        for(unsigned s : samples)
            steps += decoder.Sample(s & 1, s & 2);
        return steps;
    };
    assert(count({3, 2, 0, 1, 3}) == 1);
    assert(count({3, 1, 0, 2, 3}) == -1);
    assert(count({2, 3, 2, 2, 0, 2, 0, 1, 3}) == 1); // contact bounce
    assert(count({2, 0, 2, 3, 0, 3}) == 0); // reversal and invalid transitions
    assert(TurnPage(Voice, 1) == Tone);
    assert(TurnPage(Tone, 1) == Mod);
    assert(TurnPage(Mod, 1) == Voice);
    assert(TurnPage(Voice, -1) == Mod);
    assert(TurnPage(Mod, -1) == Tone);
    assert(TurnPage(Tone, -1) == Voice);
    assert(TurnPage(Tone, 0) == Tone);
    std::puts("PASS: encoder direction, bounce, invalid transitions and page selection");
}
