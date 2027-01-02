#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstddef>
#include <cstdio>
#include <vector>
#include <sys/auxv.h>
#include <asm/hwcap.h>

using Kernel = int32_t (*)(
    const int8_t*, const int8_t*, size_t);

#define DECLARE(name)     extern "C" int32_t name(         const int8_t*, const int8_t*, size_t);

DECLARE(scalar)
DECLARE(automatic)
DECLARE(neon)
DECLARE(auto_dot)
DECLARE(dot1)
DECLARE(dot2)
DECLARE(dot4)
DECLARE(dot8)

constexpr size_t modes = 8;
constexpr int rounds = 15;

int main()
{
    if (!(getauxval(AT_HWCAP) & HWCAP_ASIMDDP))
        return 77;

    Kernel kernels[modes] = {
        scalar, automatic, neon, auto_dot,
        dot1, dot2, dot4, dot8
    };

    const char* names[modes] = {
        "scalar", "auto", "neon", "auto-dot",
        "dot1", "dot2", "dot4", "dot8"
    };

    std::vector<int8_t> a(65536), b(65536);
    uint32_t state = 123456789u;

    for (size_t i = 0; i < a.size(); ++i) {
        state = state * 1664525u + 1013904223u;
        a[i] = int(state >> 24) - 128;
        state = state * 1664525u + 1013904223u;
        b[i] = int(state >> 24) - 128;
    }

    for (size_t n : {
        0u, 1u, 15u, 16u, 17u, 31u, 32u,
        33u, 63u, 64u, 65u, 127u, 128u,
        129u, 255u, 256u, 257u, 1024u,
        4096u, 65536u
    }) {
        int64_t expected = 0;

        for (size_t i = 0; i < n; ++i)
            expected += int64_t(a[i]) * b[i];

        for (size_t m = 0; m < modes; ++m) {
            if (kernels[m](a.data(), b.data(), n)
                != expected) {
                std::printf(
                    "FAIL %s n=%zu\n", names[m], n);
                return 1;
            }
        }
    }

    std::puts("PARITY: PASS");

    for (size_t n : {
        16u, 32u, 64u, 128u, 256u,
        1024u, 4096u, 65536u
    }) {
        const size_t calls =
            std::max<size_t>(1000, 16000000/n);

        const int64_t expected =
            int64_t(scalar(a.data(), b.data(), n))
            * int64_t(calls);

        std::vector<double> samples[modes];

        for (int r = -1; r < rounds; ++r) {
            for (size_t j = 0; j < modes; ++j) {
                size_t m = (size_t(r+1)+j)%modes;
                Kernel fn = kernels[m];
                int64_t checksum = 0;

                auto start =
                    std::chrono::steady_clock::now();

                for (size_t i = 0; i < calls; ++i)
                    checksum += fn(a.data(), b.data(), n);

                auto end =
                    std::chrono::steady_clock::now();

                if (checksum != expected)
                    return 2;

                double ns =
                    std::chrono::duration<double,
                    std::nano>(end-start).count()/calls;

                if (r >= 0)
                    samples[m].push_back(ns);
            }
        }

        double median[modes];

        for (size_t m = 0; m < modes; ++m) {
            auto& v = samples[m];
            std::sort(v.begin(), v.end());
            median[m] = v[v.size()/2];
        }

        std::printf(
            "===== n=%zu calls=%zu =====\n",
            n, calls);

        for (size_t m = 0; m < modes; ++m) {
            auto& v = samples[m];
            std::vector<double> deviations;

            for (double x : v)
                deviations.push_back(
                    x > median[m] ?
                    x-median[m] : median[m]-x);

            std::sort(
                deviations.begin(), deviations.end());

            double mad =
                deviations[deviations.size()/2];

            std::printf(
                "%-8s med=%10.3f min=%10.3f "
                "max=%10.3f MAD=%8.3f "
                "auto=%6.2fx scalar=%6.2fx\n",
                names[m], median[m],
                v.front(), v.back(), mad,
                median[1]/median[m],
                median[0]/median[m]);
        }
    }

    std::puts("BENCHMARK: PASS");
}
