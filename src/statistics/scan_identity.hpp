#pragma once
#include "scan_policy.hpp"
#include <forge_platform/identity.hpp>
#include <string>

namespace mathforge::detail {

/// Own the canonical deployment string for the lifetime of policy views.
class ScanIdentity {
public:
    ScanIdentity() {
        namespace cpu = forge::platform::cpu;
        const auto identity = cpu::deployment_identity(cpu::discover_identity());
        if (identity.state == cpu::IdentityState::complete) {
            deployment_ = identity.fingerprint;
        }
    }

    [[nodiscard]] ScanPolicyIdentity view() const {
        return {deployment_, MATHFORGE_SCAN_COMPILER, MATHFORGE_SCAN_COMPILER_VERSION,
                MATHFORGE_SCAN_PROFILE,
                std::string_view(MATHFORGE_SCAN_HIGHWAY_VERSION) == "unknown"
                    ? "" : MATHFORGE_SCAN_HIGHWAY_VERSION};
    }

private:
    std::string deployment_;
};

} // namespace mathforge::detail
