#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstddef>
#include <cstdio>
#include <cmath>
#include <vector>
#include <sys/auxv.h>
#include <asm/hwcap.h>

using Runner = int64_t (*)(
    const int8_t*, const int8_t*,
    size_t, size_t);

#define DECLARE(name) extern "C" int64_t name(     const int8_t*, const int8_t*,     size_t, size_t);

DECLARE(run_direct)
DECLARE(run_cached)
DECLARE(run_guarded)
DECLARE(run_ifunc)
DECLARE(run_fmv)

constexpr size_t modes = 5;
constexpr int rounds = 15;

int main()
{
    if (!(getauxval(AT_HWCAP) & HWCAP_ASIMDDP))
        return 77;

    Runner runners[modes] = {
        run_direct, run_cached,
        run_guarded, run_ifunc, run_fmv
    };

    const char* names[modes] = {
        "direct", "cached", "guarded",
        "ifunc", "fmv"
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
        0u, 1u, 16u, 32u, 64u,
        128u, 256u, 1024u,
        4096u, 65536u
    }) {
        size_t calls = std::max<size_t>(
            20000, 64000000/std::max<size_t>(1,n));

        calls = std::min<size_t>(calls, 5000000);

        int64_t expected = 0;

        for (size_t i = 0; i < n; ++i)
            expected += int64_t(a[i]) * b[i];

        expected *= int64_t(calls);

        std::vector<double> samples[modes];

        for (int r = -1; r < rounds; ++r) {
            for (size_t j = 0; j < modes; ++j) {
                size_t m = (size_t(r+1)+j)%modes;

                auto start =
                    std::chrono::steady_clock::now();

                int64_t checksum = runners[m](
                    a.data(),b.data(),n,calls);

                auto end =
                    std::chrono::steady_clock::now();

                if (checksum != expected) {
                    std::printf(
                        "PARITY FAIL: %s n=%zu\n",
                        names[m],n);
                    return 1;
                }

                double ns =
                    std::chrono::duration<double,
                    std::nano>(end-start).count()/calls;

                if (r >= 0)
                    samples[m].push_back(ns);
            }
        }

        double med[modes];

        for (size_t m = 0; m < modes; ++m) {
            auto& v = samples[m];
            std::sort(v.begin(),v.end());
            med[m] = v[v.size()/2];
        }

        std::printf(
            "===== n=%zu calls=%zu =====\n",
            n,calls);

        for (size_t m = 0; m < modes; ++m) {
            auto& v = samples[m];

            std::vector<double> deviations;

            for (double x : v)
                deviations.push_back(
                    std::abs(x-med[m]));

            std::sort(
                deviations.begin(),
                deviations.end());

            double mad =
                deviations[deviations.size()/2];

            std::printf(
                "%-8s med=%10.3f MAD=%8.3f "
                "min=%10.3f max=%10.3f "
                "delta=%+8.3f ns "
                "overhead=%+7.2f%%\n",
                names[m],med[m],mad,
                v.front(),v.back(),
                med[m]-med[0],
                100.0*(med[m]/med[0]-1.0));
        }
    }

    std::puts("PARITY: PASS");
    std::puts("BENCHMARK: PASS");
}
