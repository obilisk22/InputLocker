"""Safety mechanisms — failsafe timer and shutdown handling."""

from input_lock.safety.failsafe import FailsafeTimer
from input_lock.safety.shutdown import ShutdownWindow

__all__ = ["FailsafeTimer", "ShutdownWindow"]
