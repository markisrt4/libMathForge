#pragma once
#include "scan_policy.hpp"
#include <forge_platform/identity.hpp>
#include <string_view>

namespace mathforge::detail {

/// Own the canonical deployment string for the lifetime of policy views.
class ScanIdentity {
  public:
    ScanIdentity() noexcept {
        namespace cpu = forge::platform::cpu;
        try {
            identity_ = cpu::deployment_identity(cpu::discover_identity());
            if (identity_.state != cpu::IdentityState::complete) {
                identity_.fingerprint.clear();
            }
        } catch (...) {
            // Discovery is optional. Missing evidence must fail closed.
        }
    }

    [[nodiscard]] const char* state() const {
        using forge::platform::cpu::IdentityState;
        if (identity_.state == IdentityState::complete)
            return "complete";
        if (identity_.state == IdentityState::partial)
            return "partial";
        return "unavailable";
    }

    [[nodiscard]] ScanPolicyIdentity view() const {
        return {identity_.fingerprint, MATHFORGE_SCAN_COMPILER, MATHFORGE_SCAN_COMPILER_VERSION,
                MATHFORGE_SCAN_PROFILE,
                std::string_view(MATHFORGE_SCAN_HIGHWAY_VERSION) == "unknown" ||
                        std::string_view(MATHFORGE_SCAN_HIGHWAY_VERSION) == "disabled"
                    ? ""
                    : MATHFORGE_SCAN_HIGHWAY_VERSION};
    }

  private:
    forge::platform::cpu::DeploymentIdentity identity_{
        forge::platform::cpu::IdentityState::unavailable, {}};
};

/// Share the same immutable snapshot with the private benchmark ABI.
inline const ScanIdentity& scan_identity() {
    static const ScanIdentity identity;
    return identity;
}

} // namespace mathforge::detail
