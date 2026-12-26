#include "cleer_battery.h"
#include <cassert>

int main() {
    using namespace interfayce;
    assert(IsCleerBatteryNode(L"Cleer ARC 5"));
    assert(IsCleerBatteryNode(L"Cleer ARC 5 Hands-Free AG"));
    assert(!IsCleerBatteryNode(L"Cleer Dongle 3"));
    assert(!IsCleerBatteryNode(L"Other headphones"));

    constexpr uint64_t now = 100000;
    uint64_t newest{};
    CleerBattery report;
    CleerBattery sides;
    ApplyCleerLevel(sides, 1, 0x010e, 0);
    ApplyCleerLevel(sides, 1, 0x010d, 100);
    ApplyCleerLevel(sides, 1, 0x010e, 255);
    ApplyCleerLevel(sides, 2, 0x010e, 70);
    assert(sides.HasSides() && sides.left == 100 && sides.right == 0);
    ConsiderCleerReport(255, now, now, newest, report);
    ConsiderCleerReport(100, now - 86400, now, newest, report);
    ConsiderCleerReport(50, now + 1, now, newest, report);
    assert(report.percent == -1);

    ConsiderCleerReport(100, now - 3600, now, newest, report);
    assert(report.percent == 100 && report.AgeLabel() == L"1h ago");
    ConsiderCleerReport(90, now - 180, now, newest, report);
    ConsiderCleerReport(100, now - 3600, now, newest, report);
    assert(report.percent == 90 && report.AgeLabel() == L"3m ago");
    ConsiderCleerReport(0, now, now, newest, report);
    assert(report.percent == 0 && report.AgeLabel() == L"<1m ago");
}
