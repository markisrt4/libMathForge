#pragma once

// Force-included exclusively on the private module, including its definition
// units. Redeclarations preserve external linkage and the original bodies.
#include "mathforge/core/angles.hpp"
#include "mathforge/geodesy/reference_frames.hpp"

// Translate the original single-target flags to the same per-function modes.
#if defined(MF_ALGORITHM_TARGET_geodetic_to_ecef)
#define MF_ALGORITHM_geodetic_to_ecef MF_SINGLE_MODE
#elif defined(MF_ALGORITHM_TARGET_normalized_geodetic)
#define MF_ALGORITHM_normalized_geodetic MF_SINGLE_MODE
#elif defined(MF_ALGORITHM_TARGET_wrap_signed)
#define MF_ALGORITHM_wrap_signed MF_SINGLE_MODE
#endif
#if defined(MF_ALGORITHM_NOINLINE)
#define MF_SINGLE_MODE noinline
#elif defined(MF_ALGORITHM_FORCED)
#define MF_SINGLE_MODE forced
#elif defined(MF_ALGORITHM_DEFAULT)
#define MF_SINGLE_MODE default
#endif

#define MF_ATTR_default
#define MF_ATTR_noinline __attribute__((noinline))
#if defined(__clang__) && __has_attribute(always_inline)
#define MF_ATTR_forced __attribute__((always_inline))
#endif
#define MF_ATTR_IMPL(mode) MF_ATTR_##mode
#define MF_ATTR(mode) MF_ATTR_IMPL(mode)

namespace mathforge {
#ifdef MF_ALGORITHM_geodetic_to_ecef
MF_ATTR(MF_ALGORITHM_geodetic_to_ecef) Vector3 geodetic_to_ecef(GeodeticPoint);
#endif
#ifdef MF_ALGORITHM_normalized_geodetic
MF_ATTR(MF_ALGORITHM_normalized_geodetic) GeodeticPoint normalized_geodetic(GeodeticPoint);
#endif
#ifdef MF_ALGORITHM_wrap_signed
MF_ATTR(MF_ALGORITHM_wrap_signed) double wrap_signed(double);
#endif
} // namespace mathforge

#undef MF_ATTR
#undef MF_ATTR_IMPL
#undef MF_ATTR_default
#undef MF_ATTR_noinline
#undef MF_ATTR_forced
#undef MF_SINGLE_MODE
