from __future__ import annotations

import subprocess
import threading
from dataclasses import dataclass


@dataclass
class ResourceObservation:
    baseline_vram_mb: int | None = None
    peak_vram_mb: int | None = None


class NvidiaMemorySampler:
    def __init__(self, enabled: bool, interval_seconds: float = 0.25) -> None:
        self.enabled = enabled
        self.interval_seconds = interval_seconds
        self.observation = ResourceObservation()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def __enter__(self) -> "NvidiaMemorySampler":
        self.start()
        return self

    def start(self) -> None:
        if not self.enabled:
            return
        first = _read_total_vram_mb()
        self.observation.baseline_vram_mb = first
        self.observation.peak_vram_mb = first
        self._thread = threading.Thread(target=self._sample, daemon=True)
        self._thread.start()

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.stop()

    def stop(self) -> None:
        if not self.enabled:
            return
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2)
        self._capture()

    def as_dict(self) -> dict[str, int | None]:
        return {
            "baseline_vram_mb": self.observation.baseline_vram_mb,
            "peak_vram_mb": self.observation.peak_vram_mb,
        }

    def _sample(self) -> None:
        while not self._stop.wait(self.interval_seconds):
            self._capture()

    def _capture(self) -> None:
        current = _read_total_vram_mb()
        if current is None:
            return
        peak = self.observation.peak_vram_mb
        self.observation.peak_vram_mb = current if peak is None else max(peak, current)


def _read_total_vram_mb() -> int | None:
    try:
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        completed = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
            creationflags=creationflags,
        )
        if completed.returncode != 0:
            return None
        values = [int(line.strip()) for line in completed.stdout.splitlines() if line.strip()]
        return sum(values) if values else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
