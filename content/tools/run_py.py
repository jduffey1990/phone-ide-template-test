"""Mac-side runner used by verify.py: reads one job as JSON on stdin, runs it through the
shared harness, prints a sentinel line followed by the JSON result.

Job: {"mode": "check" | "run", "code": str, "tests": str | null}
"""

import json
import os
import sys

SENTINEL = "@@PHONE_IDE_RESULT@@"

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))

import py_harness  # noqa: E402


def _disable_network():
    """Checks are offline (Contract 3): any real connection attempt fails loudly."""
    import socket

    def refuse(*_args, **_kwargs):
        raise OSError("network is off during checks, pass a fake instead")

    socket.socket.connect = refuse
    socket.create_connection = refuse
    socket.getaddrinfo = refuse


def main():
    job = json.loads(sys.stdin.read())
    if job["mode"] == "check":
        _disable_network()
    if job["mode"] == "run":
        result = py_harness.run_main(job["code"])
    else:
        result = py_harness.run_checks(job["code"], job["tests"])
    sys.__stdout__.write("\n" + SENTINEL + json.dumps(result) + "\n")
    sys.__stdout__.flush()
    os._exit(0)  # do not wait on threads or atexit handlers the learner code left behind


if __name__ == "__main__":
    main()
