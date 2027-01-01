"""Private single-module benchmark protocol. Never run a scheduler in this process."""

import json
import os
import socket
import sys
from pathlib import Path
from time import monotonic_ns

if __package__:
    from .precision import EXPONENTS, NORMS, RANGES, SHAPES, Experiment, variants
    from .deployment import native_identity, unavailable
    from .run import MAX_PASSES, MAX_SIZE, WORKLOADS, load_module, scan_request
else:
    from precision import EXPONENTS, NORMS, RANGES, SHAPES, Experiment, variants
    from deployment import native_identity, unavailable
    from run import MAX_PASSES, MAX_SIZE, WORKLOADS, load_module, scan_request

VERSION = 1
LIMIT = 16384


class RequestError(RuntimeError):
    """A rejected command. The worker can still accept requests."""


def require(condition, message):
    if not condition:
        raise RequestError(message)


def positive(value, maximum):
    return type(value) is int and 1 <= value <= maximum


class Session:
    """Own the only module and its private scan selection."""

    def __init__(self):
        self.module = None
        self.size = None
        self.experiment = None
        self.target = ""
        self.verified = False
        self.stopped = False

    def reset(self):
        self.size = None
        self.experiment = None
        self.target = ""
        self.verified = False
        if self.module is not None:
            require(self.module.mf_select(b""), "target reset failed")

    def execute(self, op, args):
        require(not self.stopped, "worker stopped")
        if op == "initialize":
            require(self.module is None, "already initialized")
            path = args.get("module")
            require(args.keys() == {"module"} and isinstance(path, str) and path, "invalid module")
            self.module = load_module(Path(path))
            result = {"native_identity": native_identity(self.module), "pid": os.getpid(),
                      "scan_provenance": all(hasattr(self.module, name)
                                             for name in ("mf_last_backend", "mf_last_isa")),
                      "targets": self.module.mf_targets().decode().split(), "workloads": WORKLOADS}
            # Leave space for the response envelope even on very large topologies.
            if len(json.dumps(result)) + 128 > LIMIT:
                result["native_identity"].update(unavailable())
                if len(json.dumps(result)) + 128 > LIMIT:
                    result["native_identity"] = unavailable()
            return result
        if op == "shutdown":
            require(not args, "unexpected arguments")
            self.stopped = True
            return {}
        require(self.module is not None, "initialize first")
        if op == "reset":
            require(not args, "unexpected arguments")
            self.reset()
            return {}
        if op == "prepare":
            self.size = None
            self.verified = False
            size = args.get("size")
            self.experiment = None
            require(positive(size, MAX_SIZE), "invalid size")
            if "adapter" in args:
                if __package__:
                    from .batch_normalization import Batch
                else:
                    from batch_normalization import Batch
                require(args.keys() == {"size", "workload", "domain", "adapter", "config"}
                        and isinstance(args["config"], dict)
                        and args["config"].keys() == {"format", "allocation", "seed"},
                        "invalid batch preparation")
                self.experiment = Batch(self.module, args["workload"], args["domain"], size,
                                        args["config"], args["adapter"])
                self.size = size
                self.payload = json.dumps(self.experiment.evidence, allow_nan=False)
                return {"size": size, "length": len(self.payload)}
            if "precision" in args:
                require(args.keys() == {"size", "precision", "workload", "domain"}
                        and all(isinstance(args[k], str) for k in ("precision", "workload", "domain"))
                        and args["precision"] in variants(args["workload"])
                        and (args["domain"] in EXPONENTS or
                             (args["workload"] in NORMS and args["domain"] in RANGES))
                        and args["workload"] in SHAPES, "invalid precision request")
                self.experiment = Experiment(self.module, args["workload"], args["domain"],
                                             args["precision"], size)
                self.size = size
                return {"size": size, "precision": self.experiment.evidence}
            require(args.keys() == {"size"}, "invalid size")
            require(self.module.mf_prepare(size), "native preparation failed")
            self.size = size
            return {"size": size}
        require(self.size is not None, "prepare first")
        if op == "evidence":
            offset = args.get("offset")
            require(hasattr(self.experiment, "api") and type(offset) is int
                    and 0 <= offset < len(self.payload), "invalid evidence offset")
            return {"chunk": self.payload[offset:offset+LIMIT//3]}
        if op == "select":
            self.verified = False
            require(self.experiment is None, "precision workers have no scan target")
            target = args.get("target")
            require(args.keys() == {"target"} and isinstance(target, str) and "\0" not in target,
                    "invalid target")
            if not self.module.mf_select(target.encode()):
                self.reset()
                raise RequestError("unsupported target")
            isa = self.module.mf_isa().decode()
            if target and target != isa:
                self.reset()
                raise RequestError("selected ISA differs from request")
            self.target = target
            return {"backend": self.module.mf_backend().decode(), "isa": isa}
        if op == "parity":
            self.verified = False
            require(not args, "unexpected arguments")
            valid = self.experiment.parity() if self.experiment else self.module.mf_parity()
            require(valid, "numerical mismatch")
            self.verified = True
            return {"parity": True}
        if op == "batch":
            require(self.verified, "parity required")
            workload = args.get("workload")
            passes = args.get("passes")
            requested = None
            if "scan_target" in args:
                target = args.pop("scan_target")
                require(workload == "scan" and target == self.target, "wrong scan selection")
                requested = scan_request(target)
            require(args.keys() == {"workload", "passes"}
                    and positive(passes, MAX_PASSES), "invalid batch")
            if self.experiment:
                require(workload == self.experiment.name, "wrong precision workload")
                index, invoke = self.experiment.op, self.experiment.batch
            else:
                require(workload in WORKLOADS, "invalid batch")
                index, invoke = WORKLOADS.index(workload), self.module.mf_batch
            self.verified = False
            start = monotonic_ns()
            success = invoke(index, passes)
            elapsed = monotonic_ns() - start
            require(success, "native batch failed")
            require(type(elapsed) is int and elapsed > 0, "invalid native duration")
            clock = "api_elapsed_ns" if getattr(self.experiment, "api", False) else "native_elapsed_ns"
            result = {clock: elapsed, "processed_items": self.size * passes}
            if requested:
                actual = {"backend": self.module.mf_last_backend().decode(),
                          "isa": self.module.mf_last_isa().decode()}
                require(actual == requested, "unexpected scan fallback")
                result["actual"] = actual
            self.verified = True
            return result
        raise RequestError("unknown operation")


def reply(session, line):
    """Return one correlated response, including for invalid input."""
    sequence = None
    try:
        request = json.loads(line.decode("utf-8"))
        require(isinstance(request, dict), "expected object")
        require(positive(request.get("id"), 2**63 - 1), "invalid id")
        sequence = request["id"]
        require(request.keys() == {"version", "id", "op", "args"}, "invalid envelope")
        require(type(request["version"]) is int and request["version"] == VERSION, "invalid version")
        require(isinstance(request["op"], str) and isinstance(request["args"], dict), "invalid command")
        result = session.execute(request["op"], request["args"])
        return {"version": VERSION, "id": sequence, "result": result}
    except (ImportError, RequestError, ValueError, OSError, AttributeError, RecursionError) as error:
        return {"version": VERSION, "id": sequence, "error": str(error)[:512]}


def serve(channel):
    session = Session()
    try:
        with channel.makefile("rb") as stream:
            while not session.stopped:
                line = stream.readline(LIMIT + 1)
                if not line or len(line) > LIMIT or not line.endswith(b"\n"):
                    break
                response = json.dumps(reply(session, line)).encode() + b"\n"
                channel.sendall(response)
    finally:
        session.reset()


if __name__ == "__main__":
    with socket.socket(fileno=int(sys.argv[1])) as connection:
        serve(connection)
