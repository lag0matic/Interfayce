#include "cleer_battery.h"
#include <iostream>

int main() {
    const auto report = interfayce::CleerBatteryMonitor{}.Poll();
    if (report.HasSides()) {
        std::wcout << L"Direct ARC 5 readings: L " << report.left << L", R " << report.right << L"\n";
        return 0;
    }
    if (report.percent < 0) {
        std::wcout << L"No recent Cleer Bluetooth battery report.\n";
        return 1;
    }
    std::wcout << L"Cleer ARC 5: " << report.percent << L"% reported " << report.AgeLabel() << L"\n";
}
