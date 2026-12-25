# SPDX-License-Identifier: MIT
from .fake import FakeTarget
from .gtk import GtkTarget
from .headless import HeadlessTarget
from .ios import IosTarget
from .linuxatl import LinuxAtl

TARGETS = {t.name: t for t in (FakeTarget, GtkTarget, HeadlessTarget, IosTarget)}
LINUX_TARGETS = {name: t for name, t in TARGETS.items() if issubclass(t, LinuxAtl)}
