"""Collect Forge deployment evidence outside timing and reconcile it offline."""

import ctypes


def unavailable():
    return {"state": "unavailable", "fingerprint": ""}


def python_identity():
    try:
        from forge_platform import cpu

        identity = cpu.discover_identity()
        return {"state": identity.state.value, "fingerprint": identity.fingerprint}
    except (ImportError, AttributeError, OSError, ValueError, RuntimeError):
        return unavailable()


def native_identity(module):
    """Read the loaded module's snapshot, including its compiled policy fields."""
    try:
        read = module.mf_identity
        read.argtypes = [ctypes.c_char_p]
        read.restype = ctypes.c_char_p
        fields = ("state", "fingerprint", "compiler", "compiler_version", "profile", "highway_version")
        return {name: read(name.encode()).decode() for name in fields}
    except (AttributeError, OSError, UnicodeError):
        return unavailable()


def present(value):
    return isinstance(value, str) and bool(value.strip()) and value not in ("unknown", "disabled")


def reconcile(observer, variant):
    """Return deployment/build status and an optional exact ScanPolicyIdentity."""
    native = variant.get("native_identity")
    profile = variant["profile"]
    for source in (observer, native):
        if not isinstance(source, dict) or source.get("state") == "unavailable":
            return "unavailable", None
        if source.get("state") != "complete" or not present(source.get("fingerprint")):
            return "partial", None
    if observer["fingerprint"] != native["fingerprint"]:
        return "deployment_mismatch", None
    if not all(present(native.get(k)) for k in ("compiler", "compiler_version", "profile")):
        return "partial", None
    compiler = native["compiler"] + " " + native["compiler_version"]
    if compiler != profile.get("compiler") or native["profile"] != profile.get("effective"):
        return "build_mismatch", None
    highway = native.get("highway_version")
    if profile.get("backend") == "portable" and profile.get("highway") == "disabled" and highway == "":
        return "matched", None
    if not present(highway) or not present(profile.get("highway")):
        return "partial", None
    if (highway != profile["highway"] or profile.get("backend") != "highway"
            or native["profile"] not in ("runtime-dispatch", "native-local")):
        return "build_mismatch", None
    return "matched", {"deployment": native["fingerprint"], "compiler": native["compiler"],
                       "compiler_version": native["compiler_version"], "profile": native["profile"],
                       "highway_version": highway}


def association(status, key):
    return {"identity_status": status, "identity_eligible": key is not None, "policy_identity": key}


def reconcile_group(observations):
    """No candidate may borrow a missing or conflicting baseline identity."""
    rows = [(observer, *reconcile(observer, variant)) for observer, variant in observations]
    conflict = len({source["fingerprint"] for source, status, _ in rows if status == "matched"}) > 1
    valid = not conflict and all(status == "matched" for _, status, _ in rows)
    return [association("deployment_mismatch" if conflict else status, key if valid else None)
            for _, status, key in rows]
