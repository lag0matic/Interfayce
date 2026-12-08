#include "process_loopback_capture.h"
#include "audio_endpoint_renderer.h"
#include "broadcast_events.h"
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <ctime>

#include <Windows.h>

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

namespace {

int RunProbe(std::uint32_t processId, double seconds, const char* heading) {
    std::wstring error;
    const auto stats = interfayce::CaptureProcessLoopback(processId,
        std::chrono::milliseconds(static_cast<long long>(seconds * 1000.0)), error);
    if (!stats) {
        std::wcerr << L"Process-loopback probe failed: " << error << L'\n';
        return 1;
    }
    const double audiblePercent = stats->totalFrames == 0 ? 0.0
        : 100.0 * static_cast<double>(stats->audibleFrames)
            / static_cast<double>(stats->totalFrames);
    std::cout << heading << '\n'
              << "process_id\t" << stats->processId << '\n'
              << "format\t" << stats->sampleRate << " Hz, "
              << stats->channels << " channels, " << stats->bitsPerSample << " bit\n"
              << "frames\t" << stats->totalFrames << '\n'
              << "audible_frames_percent\t" << audiblePercent << '\n'
              << "peak\t" << stats->peak << '\n'
              << "discontinuities\t" << stats->discontinuities << '\n';
    return stats->totalFrames > 0 ? 0 : 1;
}

// State transitions only. No samples, song titles or continuous meter logging.
void LogRoute(const std::wstring& message) {
    wchar_t local[MAX_PATH]{};
    const auto length = GetEnvironmentVariableW(L"LOCALAPPDATA", local, MAX_PATH);
    if (!length || length >= MAX_PATH) return;
    auto dir = std::filesystem::path(local) / L"Interfayce" / L"logs";
    std::error_code ec;
    std::filesystem::create_directories(dir, ec);
    auto file = dir / L"broadcast.log";
    const auto bytes = std::filesystem::file_size(file, ec);
    std::wofstream log(file, !ec && bytes >= 128 * 1024 ? std::ios::trunc : std::ios::app);
    const auto now = std::time(nullptr);
    std::tm stamp{};
    localtime_s(&stamp, &now);
    log << std::put_time(&stamp, L"%F %T") << L" " << message << L'\n';
}

int RunBroadcast(const wchar_t* source, std::chrono::milliseconds duration, double gainDb) {
    using namespace std::chrono;
    using namespace interfayce;
    const HANDLE stop = CreateEventW(nullptr, TRUE, FALSE, kBroadcastStopEvent);
    const HANDLE ready = CreateEventW(nullptr, TRUE, FALSE, kBroadcastReadyEvent);
    if (!stop || !ready) {
        if (stop) CloseHandle(stop);
        if (ready) CloseHandle(ready);
        return 1;
    }
    const auto deadline = steady_clock::now() + duration;
    const double gain = std::pow(10.0, gainDb / 20.0);
    int retryMs = 500;
    bool everReady = false;
    std::wstring lastProblem;
    ResetEvent(ready);
    while (steady_clock::now() < deadline && WaitForSingleObject(stop, 0) == WAIT_TIMEOUT) {
        std::wstring error;
        const auto pid = FindProcessTreeRoot(source);
        const HANDLE process = pid ? OpenProcess(SYNCHRONIZE, FALSE, *pid) : nullptr;
        if (process) {
            AudioEndpointRenderer renderer;
            if (renderer.Start(L"CABLE Input (VB-Audio Virtual Cable)", error)) {
                bool connected = false;
                auto stopped = [&] {
                    if (WaitForSingleObject(stop, 0) != WAIT_TIMEOUT ||
                        WaitForSingleObject(process, 0) != WAIT_TIMEOUT) return true;
                    if (!connected) {
                        connected = everReady = true;
                        SetEvent(ready);
                        LogRoute(std::wstring(L"Connected ") + source + L" PID " + std::to_wstring(*pid));
                    }
                    return false;
                };
                const auto began = steady_clock::now();
                const auto remaining = duration_cast<milliseconds>(deadline - began);
                if (remaining.count() > 0)
                    CaptureProcessLoopback(*pid, remaining, error, &renderer, gain, stopped);
                ResetEvent(ready);
                if (steady_clock::now() - began >= seconds(5)) {
                    retryMs = 500;
                    lastProblem.clear();
                }
                if (error.empty()) error = L"Source process exited.";
            }
            CloseHandle(process);
        } else {
            error = std::wstring(L"Waiting for ") + source;
        }
        const auto left = duration_cast<milliseconds>(deadline - steady_clock::now()).count();
        if (left <= 0 || WaitForSingleObject(stop, 0) != WAIT_TIMEOUT) break;
        if (error != lastProblem) {
            LogRoute(L"Reconnecting: " + error);
            lastProblem = error;
        }
        if (WaitForSingleObject(stop, static_cast<DWORD>((std::min<long long>)(left, retryMs))) != WAIT_TIMEOUT) break;
        retryMs = (std::min)(retryMs * 2, 4000);
    }
    ResetEvent(ready);
    CloseHandle(ready);
    CloseHandle(stop);
    LogRoute(L"Broadcast stopped.");
    return everReady ? 0 : 1;
}

} // namespace

int main(int argc, char** argv) {
    const HRESULT comResult = CoInitializeEx(nullptr, COINIT_MULTITHREADED);
    if (FAILED(comResult)) {
        std::cerr << "Could not initialize COM for the audio engine.\n";
        return 1;
    }
    const auto uninitialize = [] { CoUninitialize(); };

    const bool spotifyProbe = argc > 1
        && std::string_view(argv[1]) == "--probe-spotify";
    const bool processProbe = argc > 1
        && std::string_view(argv[1]) == "--probe-process";
    const bool spotifyBroadcast = argc > 1
        && std::string_view(argv[1]) == "--broadcast-spotify";
    const bool chromeBroadcast = argc > 1
        && std::string_view(argv[1]) == "--broadcast-chrome";
    const bool youtubeBroadcast = argc > 1
        && std::string_view(argv[1]) == "--broadcast-youtube-music";
    const bool applicationBroadcast = spotifyBroadcast || chromeBroadcast || youtubeBroadcast;
    const bool listRenderEndpoints = argc > 1
        && std::string_view(argv[1]) == "--list-render-endpoints";
    if (listRenderEndpoints) {
        for (const auto& endpoint : interfayce::EnumerateRenderEndpoints()) {
            std::wcout << endpoint.name << L'\t' << endpoint.id << L'\n';
        }
        uninitialize();
        return 0;
    }
    if (!spotifyProbe && !processProbe && !applicationBroadcast) {
        std::cout << "Interfayce Audio Engine\n"
                  << "  --probe-spotify [seconds]\n"
                  << "  --probe-process <process-id> [seconds]\n"
                  << "  --broadcast-spotify [seconds] [--gain-db -24..24]\n"
                  << "  --broadcast-chrome [seconds] [--gain-db -24..24]\n"
                  << "  --broadcast-youtube-music [seconds] [--gain-db -24..24]\n"
                  << "  --list-render-endpoints\n";
        uninitialize();
        return 0;
    }

    std::optional<std::uint32_t> targetProcess;
    int durationArgument = 2;
    const char* heading = "PROCESS_LOOPBACK";
    if (spotifyProbe || applicationBroadcast) {
        if (spotifyProbe) targetProcess = interfayce::FindProcessTreeRoot(L"Spotify.exe");
        heading = "SPOTIFY_PROCESS_LOOPBACK";
    } else if (argc > 2) {
        try {
            targetProcess = static_cast<std::uint32_t>(std::stoul(argv[2]));
            durationArgument = 3;
        } catch (...) {
            std::cerr << "Process ID must be an unsigned integer.\n";
            uninitialize();
            return 1;
        }
    }
    if (!applicationBroadcast && !targetProcess) {
        std::cerr << ((spotifyProbe || applicationBroadcast)
            ? (chromeBroadcast
                ? "Chrome is not running; no audio process tree is available.\n"
                : youtubeBroadcast ? "YouTube Music is not running; no audio process tree is available.\n"
                : "Spotify is not running; no audio process tree is available.\n")
            : "Usage: --probe-process <process-id> [seconds]\n");
        uninitialize();
        return 1;
    }

    double seconds = applicationBroadcast ? 86400.0 : 5.0;
    if (argc > durationArgument) {
        try {
            seconds = std::clamp(std::stod(argv[durationArgument]), 0.25,
                applicationBroadcast ? 86400.0 : 30.0);
        } catch (...) {
            std::cerr << "Capture duration must be a number of seconds.\n";
            uninitialize();
            return 1;
        }
    }
    double broadcastGainDb = 12.0;
    if (applicationBroadcast) {
        for (int index = durationArgument + 1; index < argc; ++index) {
            if (std::string_view(argv[index]) != "--gain-db" || index + 1 >= argc) {
                std::cerr << "Broadcast options must use --gain-db <-24..24>.\n";
                uninitialize();
                return 1;
            }
            try {
                broadcastGainDb = std::clamp(std::stod(argv[++index]), -24.0, 24.0);
            } catch (...) {
                std::cerr << "Broadcast gain must be a number from -24 through +24 dB.\n";
                uninitialize();
                return 1;
            }
        }
    }
    int result = 0;
    if (applicationBroadcast) {
        const wchar_t* source = chromeBroadcast ? L"chrome.exe"
            : youtubeBroadcast ? L"YouTube Music.exe" : L"Spotify.exe";
        result = RunBroadcast(source,
            std::chrono::milliseconds(static_cast<long long>(seconds * 1000)), broadcastGainDb);
    } else {
        result = RunProbe(*targetProcess, seconds, heading);
    }
    uninitialize();
    return result;
}
