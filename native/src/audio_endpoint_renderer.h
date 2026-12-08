#pragma once
#include <Windows.h>
#include "broadcast_buffer.h"

#include <cstdint>
#include <memory>
#include <string>
#include <vector>

namespace interfayce {

struct RenderEndpointInfo {
    std::wstring id;
    std::wstring name;
};

std::vector<RenderEndpointInfo> EnumerateRenderEndpoints();

class AudioEndpointRenderer {
public:
    AudioEndpointRenderer();
    ~AudioEndpointRenderer();
    AudioEndpointRenderer(const AudioEndpointRenderer&) = delete;
    AudioEndpointRenderer& operator=(const AudioEndpointRenderer&) = delete;

    bool Start(const wchar_t* requiredName, std::wstring& error);
    HANDLE ReadyEvent() const;
    bool Pump(std::wstring& error);
    void Enqueue(const std::int16_t* samples, std::uint32_t frames, double multiplier);
    void Stop();

private:
    struct State;
    std::unique_ptr<State> state_;
    BroadcastBuffer buffer_;
};

} // namespace interfayce
