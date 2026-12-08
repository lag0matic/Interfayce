#include "broadcast_buffer.h"
#include <cassert>
#include <vector>

int main() {
    interfayce::BroadcastBuffer buffer;
    std::int16_t out[8]{};
    const std::int16_t signal[]{10, -10, 20, -20};
    buffer.Push(signal, 2);
    assert(buffer.Pop(out, 1) == 1 && out[0] == 10 && out[1] == -10);
    assert(buffer.Pop(out, 4) == 1 && out[0] == 20 && out[1] == -20 && out[2] == 0);
    for (int n = 0; n < 100; ++n) {
        assert(buffer.Pop(out, 4) == 0);
        assert(std::all_of(out, out + 8, [](auto sample) { return sample == 0; }));
    }
    buffer.Push(nullptr, 1);
    buffer.Push(signal, 2);
    assert(buffer.Pop(out, 3) == 3 && out[0] == 0 && out[2] == 10 && out[5] == -20);

    const unsigned count = buffer.Capacity + 7;
    std::vector<std::int16_t> input(count * 2), result(buffer.Capacity * 2);
    for (unsigned i = 0; i < input.size(); ++i) input[i] = static_cast<std::int16_t>(i);
    buffer.Push(input.data(), count);
    assert(buffer.Pop(result.data(), buffer.Capacity) == buffer.Capacity);
    assert(std::equal(result.begin(), result.end(), input.begin() + 14));
}
