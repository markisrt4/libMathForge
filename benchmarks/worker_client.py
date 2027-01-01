"""Synchronous owner of one isolated MathForge worker on Linux or Termux."""

import json
import math
import socket
import subprocess
import sys
import time
from pathlib import Path
from time import monotonic_ns

if __package__:
    from .run import scan_request
    from .worker import LIMIT, VERSION, RequestError
else:
    from run import scan_request
    from worker import LIMIT, VERSION, RequestError


def valid_batch(native, round_trip, items, expected):
    """Apply the same interval and work checks to live and persisted evidence."""
    return (type(round_trip) is int and type(native) is int and 0 < native <= round_trip
            and type(items) is int and items == expected and items > 0)


class WorkerError(RuntimeError):
    """The transport failed and the worker has been retired."""


class Worker:
    """Single-owner context manager. Calls must be serialized by the owner."""

    def __init__(self, module, *, timeout=30.0):
        if type(timeout) not in (int, float) or not math.isfinite(timeout) or not 0 < timeout <= 3600:
            raise ValueError("expected a timeout in (0, 3600] seconds")
        self.timeout = timeout
        self.sequence = 0
        self.size = None
        self.channel, child = socket.socketpair()
        try:
            with child:
                self.process = subprocess.Popen(
                    [sys.executable, "-E", "-s", str(Path(__file__).with_name("worker.py")),
                     str(child.fileno())],
                    pass_fds=(child.fileno(),), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                )
        except BaseException:
            self.channel.close()
            raise
        try:
            self.info = self._request("initialize", module=str(Path(module).resolve()))
            if self.info.get("pid") != self.process.pid:
                raise WorkerError("unexpected worker identity")
        except BaseException:
            self._reap()
            raise

    def _exchange(self, data):
        deadline = time.monotonic() + self.timeout
        self.channel.settimeout(self.timeout)
        self.channel.sendall(data)
        line = bytearray()
        while len(line) < LIMIT:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("response deadline expired")
            self.channel.settimeout(remaining)
            chunk = self.channel.recv(LIMIT - len(line))
            if not chunk:
                raise WorkerError(f"worker {self.process.pid} exited or closed the channel")
            line.extend(chunk)
            if b"\n" in chunk:
                if line.count(b"\n") != 1 or not line.endswith(b"\n"):
                    raise WorkerError("unexpected response framing")
                return json.loads(line.decode("utf-8"))
        raise WorkerError("oversized response")

    def _request(self, op, **args):
        if self.channel.fileno() < 0:
            raise WorkerError("worker closed")
        self.sequence += 1
        start = monotonic_ns() if op == "batch" else None
        data = json.dumps({"version": VERSION, "id": self.sequence, "op": op,
                           "args": args}, allow_nan=False).encode() + b"\n"
        if len(data) > LIMIT:
            raise ValueError("oversized request")
        try:
            response = self._exchange(data)
            round_trip = monotonic_ns() - start if start is not None else None
            if (not isinstance(response, dict) or type(response.get("version")) is not int
                    or response["version"] != VERSION or type(response.get("id")) is not int
                    or response["id"] != self.sequence):
                raise WorkerError("invalid response identity")
            if response.keys() == {"id", "version", "error"} and isinstance(response["error"], str):
                raise RequestError(response["error"])
            if response.keys() != {"id", "version", "result"} or not isinstance(response["result"], dict):
                raise WorkerError("invalid response payload")
            result = response["result"]
            if op == "parity" and result.get("parity") is not True:
                raise WorkerError("invalid parity response")
            if op == "prepare":
                size = result.get("size")
                if type(size) is not int or size != args["size"] or size <= 0:
                    raise WorkerError("invalid prepared size")
                self.size = size
                self.api = False
            elif op == "reset":
                self.size = None
            elif op == "batch":
                return self._batch_result(result, round_trip, args["passes"], args.get("scan_target"))
            return result
        except RequestError:
            raise
        except TimeoutError as error:
            self._reap()
            raise TimeoutError(f"worker {self.process.pid} timed out during {op}") from error
        except (OSError, ValueError, RecursionError) as error:
            self._reap()
            raise WorkerError(f"worker {self.process.pid} failed during {op}: {error}") from error
        except BaseException:
            self._reap()
            raise

    def _batch_result(self, result, round_trip, passes, target):
        clock = "api_elapsed_ns" if getattr(self, "api", False) else "native_elapsed_ns"
        native = result.get(clock)
        items = result.get("processed_items")
        fields = {clock, "processed_items"}
        if target is not None:
            fields.add("actual")
            if result.get("actual") != scan_request(target):
                raise WorkerError("invalid scan execution evidence")
        if (result.keys() != fields
                or self.size is None or not valid_batch(native, round_trip, items, self.size * passes)):
            raise WorkerError("invalid batch timing evidence")
        return {**result, "round_trip_elapsed_ns": round_trip,
                "overhead_ns": round_trip - native}

    def prepare(self, size):
        return self._request("prepare", size=size)

    def prepare_adapter(self, size, workload, domain, adapter, config):
        length = self._request("prepare", size=size, workload=workload, domain=domain,
                               adapter=adapter, config=config)["length"]
        chunks = []
        for offset in range(0, length, LIMIT//3):
            chunks.append(self._request("evidence", offset=offset)["chunk"])
        data = json.loads("".join(chunks))
        self.api = data["timer"] == "api"
        return data

    def prepare_precision(self, size, workload, domain, precision):
        return self._request("prepare", size=size, workload=workload, domain=domain,
                             precision=precision)["precision"]

    def select(self, target=""):
        return self._request("select", target=target)

    def parity(self):
        return self._request("parity")["parity"]

    def batch(self, workload, passes, *, scan_target=None):
        args = {"workload": workload, "passes": passes}
        if scan_target is not None:
            args["scan_target"] = scan_target
        return self._request("batch", **args)

    def reset(self):
        self._request("reset")

    def _reap(self, graceful=False):
        self.channel.close()
        if self.process.poll() is not None:
            return
        if graceful:
            try:
                self.process.wait(timeout=1)
                return
            except subprocess.TimeoutExpired:
                pass
        self.process.terminate()
        try:
            self.process.wait(timeout=1)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()

    def close(self):
        if self.channel.fileno() < 0:
            return
        try:
            self._request("shutdown")
        finally:
            self._reap(graceful=True)
        if self.process.returncode != 0:
            raise WorkerError(f"worker shutdown failed with status {self.process.returncode}")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        if exc_type is None:
            self.close()
        else:
            self._reap()
