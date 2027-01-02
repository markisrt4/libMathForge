#include <cstdint>
#include <cstddef>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <link.h>
#include <sys/auxv.h>

static uintptr_t base = 0;
static uintptr_t phdr = 0;

static int locate(
    dl_phdr_info* info, size_t, void*)
{
    if (reinterpret_cast<uintptr_t>(
            info->dlpi_phdr) == phdr) {
        base = info->dlpi_addr;
        return 1;
    }

    return 0;
}

int main(int argc, char** argv)
{
    if (argc != 5)
        return 1;

    phdr = getauxval(AT_PHDR);

    if (!phdr ||
        dl_iterate_phdr(locate, nullptr) != 1) {
        std::puts("Executable discovery: FAIL");
        return 2;
    }

    std::printf("Load base: 0x%zx\n", size_t(base));

    const char* names[] = {"IFUNC", "FMV"};

    for (int i = 0; i < 2; ++i) {
        uintptr_t slot =
            std::strtoull(argv[1+i*2], nullptr, 16);

        uintptr_t expected =
            std::strtoull(argv[2+i*2], nullptr, 16);

        uintptr_t selected = 0;

        std::memcpy(
            &selected,
            reinterpret_cast<const void*>(base+slot),
            sizeof(selected));

        std::printf(
            "%s slot=0x%zx selected=0x%zx "
            "expected=0x%zx %s\n",
            names[i], size_t(slot),
            size_t(selected-base),
            size_t(expected),
            selected == base+expected ?
                "PASS" : "FAIL");

        if (selected != base+expected)
            return 3;
    }

    std::puts("SELECTION: PASS");
}
