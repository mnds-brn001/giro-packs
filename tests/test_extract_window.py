from datetime import datetime
from pathlib import Path
import importlib.util

_spec = importlib.util.spec_from_file_location(
    "extract_express",
    Path(__file__).resolve().parents[1] / "scripts" / "extract_express.py",
)
extract_express = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(extract_express)


NOW = datetime(2026, 12, 3, 10, 20)


def test_livro_window_covers_thirty_days_through_today():
    start, end = extract_express.livro_window(NOW)
    assert start == datetime(2026, 11, 3, 0, 0, 0)
    assert end == datetime(2026, 12, 3, 23, 59, 59)


def test_entregues_window_defaults_to_seven_days():
    start, end = extract_express.entregues_window(NOW, None, None)
    assert start == datetime(2026, 11, 27, 0, 0, 0)
    assert end == datetime(2026, 12, 3, 23, 59, 59)


def test_entregues_window_honors_explicit_dates():
    start, end = extract_express.entregues_window(NOW, "2026-11-29", "2026-12-02")
    assert start == datetime(2026, 11, 29, 0, 0, 0)
    assert end == datetime(2026, 12, 2, 23, 59, 59)


def test_both_keeps_the_open_book_on_thirty_days():
    jobs = extract_express.jobs_for("both", NOW, "2026-11-29", "2026-12-03")
    assert [kind for kind, _start, _end in jobs] == ["livro", "entregues"]
    assert jobs[0][1:] == (datetime(2026, 11, 3, 0, 0, 0), datetime(2026, 12, 3, 23, 59, 59))
    assert jobs[1][1:] == (datetime(2026, 11, 29, 0, 0, 0), datetime(2026, 12, 3, 23, 59, 59))
