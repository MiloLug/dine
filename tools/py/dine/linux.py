# SPDX-License-Identifier: MIT
"""The Linux builds: the lock that keeps a build and the runs that read it apart, and the check that
a build is as new as its sources."""

import fcntl
import subprocess
from contextlib import contextmanager
from pathlib import Path

from . import paths
from .paths import DineError


@contextmanager
def builds(exclusive: bool):
    """The lock on the Linux builds: `linux build` holds it alone, runs that read them share it.
    The gtk and headless ATL builds write the same generated headers, and a run must not see a build
    change under it."""
    paths.OUT.mkdir(exist_ok=True)
    with open(paths.OUT / ".linux-builds.lock", "a") as lock:
        try:
            fcntl.flock(lock, (fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH) | fcntl.LOCK_NB)
        except BlockingIOError:
            busy = "in use by a build or by a run that reads them" if exclusive else "being built"
            raise DineError(f"the Linux builds are {busy}: wait for that tools/dine to end") from None
        yield


def require_fresh(build_dir: Path, rebuild: str, *targets: str, default: bool = True) -> None:
    """Raises when a meson build dir has pending work: what runs from it would be an older build
    than the sources. Checks the default targets (unless `default` is off) and `targets`."""
    if not (build_dir / "build.ninja").exists():
        raise DineError(f"no build in {build_dir}: run {rebuild}")
    for target in (*([[]] if default else []), *([t] for t in targets)):
        r = subprocess.run(["ninja", "-C", str(build_dir), "-n", *target], capture_output=True, text=True)
        if r.returncode != 0 or "no work to do" not in r.stdout:
            raise DineError(f"{build_dir} is behind its sources: run {rebuild}")
