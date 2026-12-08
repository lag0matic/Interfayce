#pragma once
#include <chrono>
#include <optional>
#include <string>
#include <string_view>
#include <utility>
namespace interfayce {
std::optional<std::string> LocalHttpRequest(std::string_view method, std::string_view path,
    std::chrono::milliseconds timeout, std::string_view body = {},
    std::pair<std::string_view, std::string_view> extraHeader = {});
}
