"""Đo latency tự động theo từng lượt hỏi đáp (Bonus C).

Ghi nhận khoảng thời gian từ lúc người dùng ngừng nói (``UserStoppedSpeakingFrame``)
đến lúc bot bắt đầu phát tiếng (``BotStartedSpeakingFrame``) vào file transcript JSONL.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable

from pipecat.frames.frames import BotStartedSpeakingFrame, UserStoppedSpeakingFrame
from pipecat.observers.base_observer import BaseObserver, FramePushed

from .transcript import TranscriptLogger


class LatencyObserver(BaseObserver):
    """Pipecat observer ghi ``role='latency'`` vào TranscriptLogger sau mỗi lượt."""

    def __init__(
        self,
        transcript: TranscriptLogger,
        clock: Callable[[], float] = time.monotonic,
    ):
        super().__init__()
        self._transcript = transcript
        self._clock = clock
        self._user_stopped_at: float | None = None

    async def on_push_frame(self, data: FramePushed) -> None:
        frame = data.frame
        if isinstance(frame, UserStoppedSpeakingFrame):
            self._user_stopped_at = self._clock()
        elif isinstance(frame, BotStartedSpeakingFrame) and self._user_stopped_at is not None:
            latency_s = round(max(0.0, self._clock() - self._user_stopped_at), 3)
            self._user_stopped_at = None
            self._transcript.write("latency", f"{latency_s:.3f}s", latency_s=latency_s)


def extract_latencies(records: list[dict]) -> list[float]:
    """Lấy danh sách ``latency_s`` hợp lệ từ các bản ghi transcript."""
    values: list[float] = []
    for rec in records:
        if rec.get("role") == "latency" and isinstance(rec.get("latency_s"), (int, float)):
            values.append(float(rec["latency_s"]))
    return values


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = max(0, min(len(sorted_vals) - 1, math.ceil(pct * len(sorted_vals)) - 1))
    return sorted_vals[idx]


def summarize_latencies(values: list[float]) -> dict[str, float | int]:
    """Tính thống kê latency: count, mean, p50, p90, min, max."""
    if not values:
        return {"count": 0, "mean": 0.0, "p50": 0.0, "p90": 0.0, "min": 0.0, "max": 0.0}
    ordered = sorted(values)
    return {
        "count": len(ordered),
        "mean": round(sum(ordered) / len(ordered), 3),
        "p50": round(_percentile(ordered, 0.5), 3),
        "p90": round(_percentile(ordered, 0.9), 3),
        "min": round(ordered[0], 3),
        "max": round(ordered[-1], 3),
    }
