"""Test-wide settings: the pulse scheduler never runs inside the test process."""

import os

os.environ["SCHEDULER_ENABLED"] = "0"
