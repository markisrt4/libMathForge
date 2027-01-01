#pragma once

// Force-included exclusively on the private module, including its definition
// units. Redeclare the selected function without changing linkage or its body.
#include "mathforge/core/angles.hpp"
#include "mathforge/geodesy/reference_frames.hpp"

#if defined(MF_ALGORITHM_NOINLINE)
#define MF_ALGORITHM_ATTRIBUTE __attribute__((noinline))
#elif defined(MF_ALGORITHM_FORCED)
#if !defined(__clang__) || !__has_attribute(always_inline)
#error "Cross-unit forced inlining requires Clang always_inline"
#endif
#define MF_ALGORITHM_ATTRIBUTE __attribute__((always_inline))
#elif defined(MF_ALGORITHM_DEFAULT)
#define MF_ALGORITHM_ATTRIBUTE
#else
#error "Missing algorithm inlining control"
#endif

namespace mathforge {
#if defined(MF_ALGORITHM_TARGET_geodetic_to_ecef)
MF_ALGORITHM_ATTRIBUTE Vector3 geodetic_to_ecef(GeodeticPoint);
#elif defined(MF_ALGORITHM_TARGET_normalized_geodetic)
MF_ALGORITHM_ATTRIBUTE GeodeticPoint normalized_geodetic(GeodeticPoint);
#elif defined(MF_ALGORITHM_TARGET_wrap_signed)
MF_ALGORITHM_ATTRIBUTE double wrap_signed(double);
#else
#error "Missing algorithm target"
#endif
} // namespace mathforge

#undef MF_ALGORITHM_ATTRIBUTE
