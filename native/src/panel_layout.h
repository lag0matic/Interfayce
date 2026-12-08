#pragma once
#include "holo_glyph.h"
#include <array>

namespace interfayce::panel {
inline constexpr unsigned Width = 768;
inline constexpr unsigned Height = 452;
inline constexpr float ContentOffset = 68;
inline constexpr float MetricsHeight = 28;
inline constexpr float HeaderBottom = 82;
inline constexpr float ContentTop = HeaderBottom + ContentOffset;
struct Bounds {
    float left, top, right, bottom;
    constexpr bool Contains(float x, float y) const {
        return x >= left && x <= right && y >= top && y <= bottom;
    }
};
enum Deck : int { Music, Desk, Space, Rig, Settings, Comms, Ask };
struct Tab {
    Deck deck;
    const wchar_t* label;
    HoloGlyph glyph;
    Bounds bounds;
};
inline constexpr std::array<Tab, 6> Tabs{{
    {Music, L"MUSIC", HoloGlyph::Music, {24, 22, 132, 76}},
    {Comms, L"COMMS", HoloGlyph::Comms, {138, 22, 246, 76}},
    {Ask, L"ASK", HoloGlyph::Assistant, {252, 22, 360, 76}},
    {Desk, L"DESK", HoloGlyph::Desktop, {366, 22, 474, 76}},
    {Space, L"SPACE", HoloGlyph::Playspace, {480, 22, 588, 76}},
    {Rig, L"RIG", HoloGlyph::Rig, {594, 22, 702, 76}},
}};
// Keep the forgiving three-pixel gutter on wrist targets.
constexpr Deck HeaderDeck(float x) {
    for (const auto& tab : Tabs)
        if (x < tab.bounds.right + 3) return tab.deck;
    return Settings;
}
static_assert(HeaderDeck(134) == Music && HeaderDeck(135) == Comms);
static_assert(HeaderDeck(705) == Settings);

inline constexpr Bounds DragMode{390, 302, 714, 346};
inline constexpr Bounds MusicPlayer{42, 181, 242, 221};
inline constexpr Bounds MusicBroadcastSource{254, 181, 482, 221};
static_assert(MusicPlayer.Contains(140, 200));
static_assert(!MusicPlayer.Contains(248, 200));
static_assert(MusicBroadcastSource.Contains(370, 200));
static_assert(!MusicBroadcastSource.Contains(520, 225));
// The status row is deliberately outside every existing content hit target.
constexpr float ContentY(float y) {
    return y >= ContentTop ? y - ContentOffset : y > HeaderBottom ? -1000.0F : y;
}
static_assert(ContentY(49) == 49);
static_assert(ContentY(102) == -1000);
static_assert(ContentY(355) == 287);
}
