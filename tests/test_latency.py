from __future__ import annotations

from dataclasses import dataclass

from pipecat.frames.frames import BotStartedSpeakingFrame, UserStoppedSpeakingFrame

from voice_agent.cli import main
from voice_agent.latency import LatencyObserver, extract_latencies, summarize_latencies
from voice_agent.transcript import TranscriptLogger, read_transcript


@dataclass
class _FakePushed:
    frame: object


def test_summarize_latencies_empty():
    stats = summarize_latencies([])
    assert stats["count"] == 0
    assert stats["mean"] == 0.0
    assert stats["p90"] == 0.0


def test_summarize_latencies_values():
    stats = summarize_latencies([1.0, 2.0, 3.0, 4.0, 5.0])
    assert stats == {
        "count": 5,
        "mean": 3.0,
        "p50": 3.0,
        "p90": 5.0,
        "min": 1.0,
        "max": 5.0,
    }


def test_extract_latencies_ignores_other_roles():
    records = [
        {"role": "user", "text": "hello"},
        {"role": "latency", "text": "1.250s", "latency_s": 1.25},
        {"role": "assistant", "text": "hi"},
        {"role": "latency", "text": "2.500s", "latency_s": 2.5},
        {"role": "latency", "text": "bad"},
    ]
    assert extract_latencies(records) == [1.25, 2.5]


async def test_latency_observer_records_turn_duration(tmp_path):
    now = 100.0

    def fake_clock():
        return now

    logger = TranscriptLogger("test01", log_dir=tmp_path)
    obs = LatencyObserver(logger, clock=fake_clock)

    await obs.on_push_frame(_FakePushed(frame=BotStartedSpeakingFrame()))
    assert not logger.path.exists()

    await obs.on_push_frame(_FakePushed(frame=UserStoppedSpeakingFrame()))
    now = 101.432
    await obs.on_push_frame(_FakePushed(frame=BotStartedSpeakingFrame()))
    # Duplicate BotStartedSpeakingFrame without a new UserStoppedSpeakingFrame is ignored.
    now = 105.0
    await obs.on_push_frame(_FakePushed(frame=BotStartedSpeakingFrame()))

    records = read_transcript(logger.path)
    assert len(records) == 1
    assert records[0]["role"] == "latency"
    assert records[0]["latency_s"] == 1.432


def test_cli_latency_command(tmp_path, capsys):
    logger = TranscriptLogger("cli01", log_dir=tmp_path)
    logger.write("latency", "1.000s", latency_s=1.0)
    logger.write("latency", "2.000s", latency_s=2.0)

    rc = main(["latency", str(tmp_path / "transcript-*.jsonl")])
    out = capsys.readouterr().out
    assert rc == 0
    assert "Turns  : 2" in out
    assert "Mean   : 1.500s" in out
    assert "P90    : 2.000s" in out
