#include "cleer_battery.h"

#include <windows.h>
#include <setupapi.h>
#include <initguid.h>
#include <devpkey.h>
#include <cwchar>
#include <winrt/Windows.Devices.Bluetooth.h>
#include <winrt/Windows.Devices.Bluetooth.GenericAttributeProfile.h>
#include <winrt/Windows.Foundation.Collections.h>
#include <winrt/Windows.Storage.Streams.h>

namespace interfayce {
namespace {
// Windows Bluetooth battery percentage and its last-update FILETIME.
constexpr GUID batteryProperties{0x104ea319, 0x6ee2, 0x4701, {0xbd, 0x47, 0x8d, 0xdb, 0xf4, 0x25, 0xbb, 0xe5}};
constexpr DEVPROPKEY batteryLevel{batteryProperties, 2};
constexpr DEVPROPKEY batteryUpdated{batteryProperties, 7};

uint64_t Seconds(FILETIME time) {
    return ((static_cast<uint64_t>(time.dwHighDateTime) << 32) | time.dwLowDateTime) / 10000000;
}

uint64_t NowSeconds() {
    FILETIME time{};
    GetSystemTimeAsFileTime(&time);
    return Seconds(time);
}

uint64_t LeAddress(HDEVINFO devices, SP_DEVINFO_DATA& node) {
    wchar_t id[MAX_PATH]{};
    if (!SetupDiGetDeviceInstanceIdW(devices, &node, id, MAX_PATH, nullptr)) return 0;
    const std::wstring_view path(id);
    constexpr std::wstring_view prefix = L"BTHLE\\DEV_";
    if (!path.starts_with(prefix)) return 0;
    const auto address = path.substr(prefix.size(), path.find(L'\\', prefix.size()) - prefix.size());
    if (address.size() != 12 || address.find_first_not_of(L"0123456789abcdefABCDEF") != address.npos) return 0;
    return std::wcstoull(id + prefix.size(), nullptr, 16);
}

using namespace winrt::Windows::Devices::Bluetooth;
using namespace winrt::Windows::Devices::Bluetooth::GenericAttributeProfile;
using namespace winrt::Windows::Foundation;

// A single deadline covers discovery and both reads. Nothing on the wrist waits for radio I/O.
template<class Operation>
auto ReadBefore(const Operation& operation, std::chrono::steady_clock::time_point deadline) {
    const auto remaining = deadline - std::chrono::steady_clock::now();
    if (remaining <= remaining.zero() ||
        operation.wait_for(std::chrono::duration_cast<TimeSpan>(remaining)) == AsyncStatus::Started) {
        operation.Cancel();
        throw winrt::hresult_error(HRESULT_FROM_WIN32(ERROR_TIMEOUT));
    }
    return operation.GetResults();
}

CleerBattery DirectLevels(uint64_t address) {
    CleerBattery result;
    try {
        winrt::init_apartment();
        struct Apartment { ~Apartment() { winrt::uninit_apartment(); } } apartment;
        const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(10);
        auto buds = ReadBefore(BluetoothLEDevice::FromBluetoothAddressAsync(address), deadline);
        if (!buds) return result;
        auto services = ReadBefore(buds.GetGattServicesForUuidAsync(
            GattServiceUuids::Battery(), BluetoothCacheMode::Cached), deadline);
        if (services.Status() != GattCommunicationStatus::Success) return result;
        for (auto service : services.Services()) {
            const auto chars = ReadBefore(service.GetCharacteristicsForUuidAsync(
                GattCharacteristicUuids::BatteryLevel(), BluetoothCacheMode::Cached), deadline);
            if (chars.Status() != GattCommunicationStatus::Success) continue;
            for (auto ch : chars.Characteristics()) {
                if (std::chrono::steady_clock::now() >= deadline) return result;
                const auto read = ReadBefore(ch.ReadValueAsync(BluetoothCacheMode::Uncached), deadline);
                if (read.Status() == GattCommunicationStatus::Unreachable) return result;
                if (read.Status() != GattCommunicationStatus::Success || read.Value().Length() != 1) continue;
                const auto value = winrt::Windows::Storage::Streams::DataReader::FromBuffer(read.Value()).ReadByte();
                for (auto fmt : ch.PresentationFormats()) ApplyCleerLevel(result, fmt.Namespace(), fmt.Description(), value);
            }
            service.Close();
        }
        buds.Close();
    } catch (const winrt::hresult_error&) {
        // Radio off, timed out, or the device disappeared. Keep any side already read.
    }
    return result;
}

bool ReadProperty(HDEVINFO devices, SP_DEVINFO_DATA& node, const DEVPROPKEY& key,
                  DEVPROPTYPE expected, void* out, DWORD size) {
    DEVPROPTYPE type{};
    DWORD used{};
    return SetupDiGetDevicePropertyW(devices, &node, &key, &type, static_cast<BYTE*>(out),
                                     size, &used, 0) && type == expected && used == size;
}
}

bool IsCleerBatteryNode(std::wstring_view name) {
    return name == L"Cleer ARC 5" || name == L"Cleer ARC 5 Gaming"
        || name == L"Cleer ARC 5 Hands-Free AG" || name == L"Cleer ARC 5 Gaming Hands-Free AG";
}

void ConsiderCleerReport(int percent, uint64_t reported, uint64_t now,
                         uint64_t& newest, CleerBattery& result) {
    if (percent < 0 || percent > 100 || reported <= newest || reported > now) return;
    const auto ageMinutes = (now - reported) / 60;
    if (ageMinutes >= 24 * 60) return;
    newest = reported;
    result = {percent, static_cast<int>(ageMinutes)};
}

std::wstring CleerBattery::AgeLabel() const {
    if (minutesAgo == 0) return L"<1m ago";
    if (minutesAgo >= 60) return std::to_wstring(minutesAgo / 60) + L"h ago";
    return std::to_wstring(minutesAgo) + L"m ago";
}

void ApplyCleerLevel(CleerBattery& report, unsigned nameSpace, unsigned description, int percent) {
    if (nameSpace != 1 || percent < 0 || percent > 100) return;
    if (description == 0x010d) report.left = percent;
    if (description == 0x010e) report.right = percent;
}

CleerBattery CleerBatteryMonitor::Poll() {
    const auto now = NowSeconds();
    uint64_t address{};
    uint64_t newest{};
    CleerBattery result;
    for (const auto enumerator : {L"BTHLE", L"BTHENUM"}) {
        const auto devices = SetupDiGetClassDevsW(nullptr, enumerator, nullptr, DIGCF_PRESENT | DIGCF_ALLCLASSES);
        if (devices == INVALID_HANDLE_VALUE) continue;
        SP_DEVINFO_DATA node{sizeof(SP_DEVINFO_DATA)};
        for (DWORD i = 0; SetupDiEnumDeviceInfo(devices, i, &node); ++i) {
            wchar_t name[256]{};
            DEVPROPTYPE type{};
            if (!SetupDiGetDevicePropertyW(devices, &node, &DEVPKEY_Device_FriendlyName, &type,
                    reinterpret_cast<BYTE*>(name), sizeof(name), nullptr, 0)
                || type != DEVPROP_TYPE_STRING || !IsCleerBatteryNode(name)) continue;
            if (!address) address = LeAddress(devices, node);
            BYTE percent{};
            FILETIME updated{};
            if (ReadProperty(devices, node, batteryLevel, DEVPROP_TYPE_BYTE, &percent, sizeof(percent))
                && ReadProperty(devices, node, batteryUpdated, DEVPROP_TYPE_FILETIME, &updated, sizeof(updated))) {
                ConsiderCleerReport(percent, Seconds(updated), now, newest, result);
            }
        }
        SetupDiDestroyDeviceInfoList(devices);
    }
    if (address && std::chrono::steady_clock::now() >= nextAttempt_) {
        auto direct = DirectLevels(address);
        if (direct.HasSides()) {
            lastDirect_ = direct;
            lastRead_ = NowSeconds();
            nextAttempt_ = std::chrono::steady_clock::time_point{};
            return direct;
        }
        nextAttempt_ = std::chrono::steady_clock::now() + std::chrono::minutes(15);
    }
    if (lastRead_ && lastRead_ >= newest && lastRead_ <= now && now - lastRead_ < 86400) {
        lastDirect_.minutesAgo = static_cast<int>((now - lastRead_) / 60);
        return lastDirect_;
    }
    return result;
}
}
