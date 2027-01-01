// Research-only typed kernels. No MathForge SDK or dispatch entry points.
#include <algorithm>
#include <cmath>
#include <cstddef>
#include <limits>
#ifdef MF_BENCH_CPU
#include <forge_platform/cpu.hpp>
#endif

namespace {
using Size = std::size_t;
static_assert(sizeof(float) == 4 && sizeof(double) == 8 &&
              std::numeric_limits<float>::is_iec559 && std::numeric_limits<double>::is_iec559);

template <class T, Size op> void pass(const T* in, T* out, Size n) {
    if (op == 8) {
        T mean = 0, peak = 0;
        for (Size i = 0; i < n; ++i) {
            mean += in[i] / static_cast<T>(n);
            peak = std::max(peak, std::abs(in[i]));
        }
        out[0] = mean;
        out[1] = peak;
        return;
    }
    if (op == 9) {
        for (Size i = 0; i < n; ++i) {
            out[i] = in[i] * T(0.75) + T(0.125);
        }
        return;
    }
    if (op == 6) {
        // Hamilton product with (1,1,1,1)/2 followed by unit normalization.
        for (Size i = 0; i < 4 * n; i += 4) {
            const T w = in[i] / 2, x = in[i + 1] / 2, y = in[i + 2] / 2, z = in[i + 3] / 2;
            const T a = w - x - y - z, b = w + x + y - z;
            const T c = w - x + y + z, d = w + x - y + z;
            const T norm = std::hypot(std::hypot(a, b), std::hypot(c, d));
            out[i] = a / norm;
            out[i + 1] = b / norm;
            out[i + 2] = c / norm;
            out[i + 3] = d / norm;
        }
        return;
    }
    for (Size i = 0; i < n; ++i) {
        const Size j = 3 * i;
        const T x = in[j], y = in[j + 1], z = in[j + 2];
        switch (op) {
        case 0:
            out[j] = x + y;
            out[j + 1] = y + z;
            out[j + 2] = z + x;
            break;
        case 1:
            out[j] = x * T(0.7);
            out[j + 1] = y * T(-0.3);
            out[j + 2] = z * T(0.9);
            break;
        case 2:
            out[i] = x * T(0.7) - y * T(0.3) + z * T(0.9);
            break;
        case 3:
            out[i] = std::hypot(x, y, z);
            break;
        case 4: {
            const T norm = std::hypot(x, y, z);
            out[j] = x / norm;
            out[j + 1] = y / norm;
            out[j + 2] = z / norm;
            break;
        }
        case 5:
            out[j] = x * T(0.7) - y * T(0.3) + z * T(0.9);
            out[j + 1] = y * T(0.7) - z * T(0.3) + x * T(0.9);
            out[j + 2] = z * T(0.7) - x * T(0.3) + y * T(0.9);
            break;
        case 7: {
            // Active rotation by (0.8, 0, 0, 0.6) using two cross products.
            const T tx = -T(0.6) * y * 2, ty = T(0.6) * x * 2;
            out[j] = x + T(0.8) * tx - T(0.6) * ty;
            out[j + 1] = y + T(0.8) * ty + T(0.6) * tx;
            out[j + 2] = z;
            break;
        }
        }
    }
}

// Leave headroom for four squares. Every nonzero square must be normal.
template <class T, Size width> bool direct_safe(const T* v) {
    constexpr T low = std::numeric_limits<T>::digits == 24 ? 0x1p-63 : 0x1p-511;
    constexpr T high = std::numeric_limits<T>::digits == 24 ? 0x1p62 : 0x1p510;
    bool nonzero = false;
    for (Size k = 0; k < width; ++k) {
        const T a = std::abs(v[k]);
        if (a != 0) {
            if (!(a >= low && a <= high)) {
                return false;
            }
            nonzero = true;
        }
    }
    return nonzero;
}

template <class T, Size width> T robust(const T* v) {
    if constexpr (width == 3) {
        return std::hypot(v[0], v[1], v[2]);
    } else {
        return std::hypot(std::hypot(v[0], v[1]), std::hypot(v[2], v[3]));
    }
}

enum class Method { robust, scaled, guarded, hybrid, hybrid_unit };
enum class Route : Size { direct, scaled, robust };

template <class T, Size width> T finite_scale(const T* v) {
    T scale = 0;
    for (Size k = 0; k < width; ++k) {
        if (!std::isfinite(v[k])) {
            return 0;
        }
        scale = std::max(scale, std::abs(v[k]));
    }
    return scale;
}

template <class T, Size width> Route hybrid_route(const T* v, T& scale) {
    if (direct_safe<T, width>(v)) {
        return Route::direct;
    }
    scale = finite_scale<T, width>(v);
    return scale > 0 ? Route::scaled : Route::robust;
}

template <class T, Size width> T direct_length(const T* v) {
    T sum = v[0] * v[0];
    for (Size k = 1; k < width; ++k) {
        sum += v[k] * v[k];
    }
    return std::sqrt(sum);
}

template <class T, Size width> T scaled_length(const T* v, T scale, T* ratios) {
    T sum = 0;
    for (Size k = 0; k < width; ++k) {
        ratios[k] = v[k] / scale;
        sum += ratios[k] * ratios[k];
    }
    return std::sqrt(sum);
}

// Only this call boundary varies. norm_pass stays addressable by the kernel table.
#if defined(MF_STUDY_NOINLINE)
#if !__has_attribute(noinline)
#error "Compiler does not support noinline"
#endif
#define MF_LENGTH_INLINE __attribute__((noinline))
#elif defined(MF_STUDY_FORCED)
#if !__has_attribute(always_inline)
#error "Compiler does not support always_inline"
#endif
#define MF_LENGTH_INLINE inline __attribute__((always_inline))
#else
#define MF_LENGTH_INLINE
#endif

// For hybrid_unit, return the denominator and numerator in the same scaled coordinates.
template <class T, Size width, Method method> MF_LENGTH_INLINE T magnitude(const T*& v, T* ratios) {
    if constexpr (method == Method::robust) {
        return robust<T, width>(v);
    } else if constexpr (method == Method::guarded) {
        return direct_safe<T, width>(v) ? direct_length<T, width>(v) : robust<T, width>(v);
    } else {
        T scale = 0;
        if constexpr (method == Method::scaled) {
            scale = finite_scale<T, width>(v);
            if (scale == 0) {
                return robust<T, width>(v);
            }
        } else {
            const Route route = hybrid_route<T, width>(v, scale);
            if (route == Route::direct) {
                return direct_length<T, width>(v);
            }
            if (route == Route::robust) {
                return robust<T, width>(v);
            }
        }
        const T length = scaled_length<T, width>(v, scale, ratios);
        if constexpr (method == Method::hybrid_unit) {
            v = ratios;
            return length;
        }
        return scale * length;
    }
}

#undef MF_LENGTH_INLINE

template <class T, Size width, Method method, bool normalize = true>
void norm_pass(const T* in, T* out, Size n) {
    for (Size i = 0; i < n; ++i) {
        const T* v = in + i * width;
        T ratios[width];
        const T length = magnitude<T, width, method>(v, ratios);
        if constexpr (normalize) {
            const bool valid = length > 0 && std::isfinite(length);
            for (Size k = 0; k < width; ++k) {
                out[i * width + k] = valid ? v[k] / length : std::numeric_limits<T>::quiet_NaN();
            }
        } else {
            out[i] = length;
        }
    }
}

template <class T, Size width> Size direct_count(const void* input, Size n) {
    Size count = 0;
    for (Size i = 0; i < n; ++i) {
        count += direct_safe<T, width>(static_cast<const T*>(input) + i * width);
    }
    return count;
}

template <class T, Size width> void hybrid_counts(const void* input, Size n, Size* counts) {
    for (Size i = 0; i < n; ++i) {
        T scale = 0;
        const auto route = hybrid_route<T, width>(static_cast<const T*>(input) + i * width, scale);
        ++counts[static_cast<Size>(route)];
    }
}

template <class T> void repeat(Size op, const void* in, void* out, Size n, Size passes) {
    // The caller observes the output buffer. Keep repeated passes opaque to the optimizer.
    using Kernel = void (*)(const T*, T*, Size);
    static constexpr Kernel kernels[] = {
        pass<T, 0>, pass<T, 1>, pass<T, 2>, pass<T, 3>, pass<T, 4>,
        pass<T, 5>, pass<T, 6>, pass<T, 7>, pass<T, 8>, pass<T, 9>,
        norm_pass<T, 3, Method::robust, false>, norm_pass<T, 3, Method::scaled, false>,
        norm_pass<T, 3, Method::guarded, false>,
        norm_pass<T, 3, Method::robust>, norm_pass<T, 3, Method::scaled>,
        norm_pass<T, 3, Method::guarded>,
        norm_pass<T, 4, Method::robust>, norm_pass<T, 4, Method::scaled>,
        norm_pass<T, 4, Method::guarded>,
        norm_pass<T, 3, Method::hybrid>, norm_pass<T, 3, Method::hybrid_unit>,
        norm_pass<T, 4, Method::hybrid>, norm_pass<T, 4, Method::hybrid_unit>};
    volatile Kernel invoke = kernels[op];
    for (Size i = 0; i < passes; ++i) {
        invoke(static_cast<const T*>(in), static_cast<T*>(out), n);
    }
}
} // namespace

extern "C" bool mf_precision(Size op, Size bytes, const void* in, void* out, Size n, Size passes) {
    if (op >= 23 || !in || !out || !n || !passes || (bytes != 4 && bytes != 8)) {
        return false;
    }
    (bytes == 4 ? repeat<float> : repeat<double>)(op, in, out, n, passes);
    return true;
}

extern "C" Size mf_direct_count(Size bytes, Size width, const void* input, Size n) {
    if (width == 3) {
        return (bytes == 4 ? direct_count<float, 3> : direct_count<double, 3>)(input, n);
    }
    return (bytes == 4 ? direct_count<float, 4> : direct_count<double, 4>)(input, n);
}

extern "C" void mf_hybrid_counts(Size bytes, Size width, const void* input, Size n, Size* counts) {
    std::fill_n(counts, 3, Size{0});
    if (width == 3) {
        (bytes == 4 ? hybrid_counts<float, 3> : hybrid_counts<double, 3>)(input, n, counts);
    } else {
        (bytes == 4 ? hybrid_counts<float, 4> : hybrid_counts<double, 4>)(input, n, counts);
    }
}

extern "C" void mf_precision_limits(int* values) {
    using Limits = std::numeric_limits<long double>;
    values[0] = sizeof(long double);
    values[1] = Limits::digits;
    values[2] = Limits::min_exponent;
    values[3] = Limits::max_exponent;
    values[4] = Limits::radix;
}

extern "C" bool mf_precision_cpu(int* values) {
#ifdef MF_BENCH_CPU
    namespace cpu = forge::platform::cpu;
    using cpu::Isa;
    const auto caps = cpu::detect();
    *values++ = static_cast<int>(caps.sve_bytes);
    for (auto isa : {Isa::sse2, Isa::avx, Isa::avx2, Isa::avx512f, Isa::neon_fp, Isa::sve, Isa::sve2}) {
        *values++ = cpu::supports(caps, isa);
        *values++ = cpu::eligible(caps, isa);
    }
    return true;
#else
    (void)values;
    return false;
#endif
}
