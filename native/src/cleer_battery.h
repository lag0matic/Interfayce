#pragma once
#include <chrono>
#include <cstdint>
#include <string>
#include <string_view>

namespace interfayce {
struct CleerBattery {
    int percent{-1};
    int minutesAgo{};
    int left{-1};
    int right{-1};
    bool HasSides() const { return left >= 0 || right >= 0; }
    bool operator==(const CleerBattery&) const = default;
    std::wstring AgeLabel() const;
};

bool IsCleerBatteryNode(std::wstring_view name);
// Times are in seconds on the same clock. Only timestamped Windows reports are eligible.
void ConsiderCleerReport(int percent, uint64_t reported, uint64_t now,
                         uint64_t& newest, CleerBattery& result);
// Bluetooth SIG presentation descriptors identify sides even if service order changes.
void ApplyCleerLevel(CleerBattery& report, unsigned nameSpace, unsigned description, int percent);

class CleerBatteryMonitor {
public:
    CleerBattery Poll();
private:
    CleerBattery lastDirect_;
    uint64_t lastRead_{};
    std::chrono::steady_clock::time_point nextAttempt_{};
};
}
