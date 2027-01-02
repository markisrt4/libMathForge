#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <vector>

using Kernel = uint32_t (*)(uint32_t);

extern "C" uint32_t direct(uint32_t);
extern "C" uint32_t indirect(uint32_t);
extern "C" uint32_t guarded(uint32_t);
extern "C" Kernel cached_kernel();
uint32_t multiversion(uint32_t);

constexpr uint32_t count = 10000000;
constexpr int rounds = 15;

template<class F>
double measure(F fn) {
    uint32_t x = 0;
    auto start = std::chrono::steady_clock::now();

    for (uint32_t i = 0; i < count; ++i)
        x = fn(x);

    auto end = std::chrono::steady_clock::now();

    if (x != count) {
        std::fprintf(stderr, "Parity failure: %u\n", x);
        std::abort();
    }

    return std::chrono::duration<double, std::nano>(
        end - start).count() / count;
}

int main() {
    Kernel cached = cached_kernel();
    const char* names[] = {
        "direct", "cached", "guarded", "ifunc", "fmv"
    };

    std::vector<double> samples[5];

    auto run = [&](int mode) {
        switch (mode) {
            case 0: return measure([](uint32_t x) {
                return direct(x);
            });
            case 1: return measure([&](uint32_t x) {
                return cached(x);
            });
            case 2: return measure([](uint32_t x) {
                return guarded(x);
            });
            case 3: return measure([](uint32_t x) {
                return indirect(x);
            });
            default: return measure([](uint32_t x) {
                return multiversion(x);
            });
        }
    };

    for (int mode = 0; mode < 5; ++mode)
        run(mode);

    for (int round = 0; round < rounds; ++round) {
        for (int offset = 0; offset < 5; ++offset) {
            int mode = (round + offset) % 5;
            double ns = run(mode);
            samples[mode].push_back(ns);
            std::printf("round=%d mode=%s ns/call=%.4f\n",
                        round, names[mode], ns);
        }
    }

    std::puts("===== Summary =====");

    for (int mode = 0; mode < 5; ++mode) {
        auto& v = samples[mode];
        std::sort(v.begin(), v.end());
        double median = v[v.size()/2];

        std::vector<double> deviations;
        for (double x : v)
            deviations.push_back(
                x > median ? x-median : median-x);

        std::sort(deviations.begin(), deviations.end());

        std::printf(
            "%-10s median=%.4f min=%.4f max=%.4f MAD=%.4f ns/call\n",
            names[mode], median, v.front(), v.back(),
            deviations[deviations.size()/2]);
    }

    std::puts("PARITY: PASS");
}
