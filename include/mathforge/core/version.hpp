#pragma once
#include <string_view>

namespace mathforge {
/** @brief Return the native library version. */
[[nodiscard]] std::string_view version() noexcept;
} // namespace mathforge
