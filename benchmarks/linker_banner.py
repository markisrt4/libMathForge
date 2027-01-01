"""Parse the compiler study's -Wl,-v output without dropping vendor identity."""

import re

# GNU ld often puts its binutils package description before the version.
# LLD normally puts a compatibility note after it.
_BANNER = re.compile(
    r"(?:(?!(?:LLD|GNU ld)\s)[A-Za-z0-9][A-Za-z0-9_.+-]*[ \t]+)*"
    r"(?P<family>LLD|GNU ld)[ \t]+(?:\([^()]*\)[ \t]+)?(?:version[ \t]+)?"
    r"[0-9]+(?:\.[0-9]+)*(?:[-+~][A-Za-z0-9_.+~-]+)?(?:[ \t]+\([^()]*\))*"
)


def selected_linker(command):
    drivers = [arg for arg in command if arg.startswith("-fuse-ld=")]
    families = {"-fuse-ld=lld": "LLD", "-fuse-ld=bfd": "GNU ld"}
    if len(drivers) != 1 or drivers[0] not in families or "-Wl,-v" not in command:
        raise ValueError("Missing or ambiguous study linker selection")
    return families[drivers[0]]


def linker_banner(text, expected):
    """Return the unique complete banner, allowing unrelated diagnostic lines."""
    if not isinstance(text, str):
        raise ValueError("Expected linker version text")
    banners = {}
    for line in text.splitlines():
        match = _BANNER.fullmatch(line.strip())
        if match:
            banners[line] = match["family"]
    if not banners:
        raise ValueError("Missing linker version from -Wl,-v")
    if len(banners) != 1:
        raise ValueError("Conflicting linker versions from -Wl,-v")
    banner, family = next(iter(banners.items()))
    if family != expected:
        raise ValueError(f"Expected {expected} linker, got {banner!r}")
    return banner
