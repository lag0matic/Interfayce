#pragma once
#include <algorithm>
#include <array>
#include <cstdint>

namespace interfayce {
// Capture and render have independent clocks. Limit queued stereo audio to
// 100 ms, retaining the newest frames if the cable falls behind.
class BroadcastBuffer {
public:
    static constexpr unsigned Capacity = 4800;

    void Push(const std::int16_t* samples, unsigned frames) {
        if (frames > Capacity) {
            if (samples) samples += (frames - Capacity) * 2;
            frames = Capacity;
        }
        const unsigned first = (std::min)(frames, Capacity - write_);
        if (samples) {
            std::copy_n(samples, first * 2, pcm_.data() + write_ * 2);
            std::copy_n(samples + first * 2, (frames - first) * 2, pcm_.data());
        } else {
            std::fill_n(pcm_.data() + write_ * 2, first * 2, 0);
            std::fill_n(pcm_.data(), (frames - first) * 2, 0);
        }
        write_ = (write_ + frames) % Capacity;
        count_ = (std::min)(Capacity, count_ + frames);
    }

    unsigned Pop(std::int16_t* out, unsigned frames) {
        const unsigned copied = (std::min)(count_, frames);
        const unsigned start = (write_ + Capacity - count_) % Capacity;
        const unsigned first = (std::min)(copied, Capacity - start);
        std::copy_n(pcm_.data() + 2 * start, 2 * first, out);
        std::copy_n(pcm_.data(), 2 * (copied - first), out + 2 * first);
        std::fill(out + copied * 2, out + frames * 2, 0);
        count_ -= copied;
        return copied;
    }
private:
    std::array<std::int16_t, Capacity * 2> pcm_{};
    unsigned write_{}, count_{};
};
}
