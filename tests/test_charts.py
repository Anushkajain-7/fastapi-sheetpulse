"""Unit tests for chart generation."""

import os
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest


class TestChartGeneration:
    def test_plot_timeseries_creates_file(self):
        """Verify that _plot_timeseries creates a PNG file."""
        from app.charts.generator import _plot_timeseries

        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = Path(tmpdir) / "test_chart.png"
            times = [datetime(2025, 1, 1) + timedelta(hours=i) for i in range(24)]
            values = [20.0 + i * 0.5 for i in range(24)]

            _plot_timeseries(
                times=times,
                values=values,
                title="Test Chart",
                ylabel="Temperature (°C)",
                color="#FF6B6B",
                filepath=filepath,
            )

            assert filepath.exists()
            assert filepath.stat().st_size > 0
            # Verify it's a PNG (starts with PNG magic bytes)
            with open(filepath, "rb") as f:
                header = f.read(8)
                assert header[1:4] == b"PNG"

    def test_plot_with_anomalies(self):
        """Verify chart generation with anomaly markers."""
        from app.charts.generator import _plot_timeseries

        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = Path(tmpdir) / "anomaly_chart.png"
            times = [datetime(2025, 1, 1) + timedelta(hours=i) for i in range(24)]
            values = [20.0] * 24

            _plot_timeseries(
                times=times,
                values=values,
                title="Anomaly Test",
                ylabel="Temp",
                color="#FF6B6B",
                filepath=filepath,
                anomaly_times=[times[10], times[15]],
                anomaly_values=[30.0, 35.0],
            )

            assert filepath.exists()
            assert filepath.stat().st_size > 0

    def test_plot_with_rolling_average(self):
        """Verify chart with rolling average overlay."""
        from app.charts.generator import _plot_timeseries

        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = Path(tmpdir) / "rolling_chart.png"
            times = [datetime(2025, 1, 1) + timedelta(hours=i) for i in range(24)]
            values = [20.0 + i * 0.3 for i in range(24)]
            rolling = [None] * 5 + [20.0 + i * 0.3 for i in range(5, 24)]

            _plot_timeseries(
                times=times,
                values=values,
                title="Rolling Test",
                ylabel="Temp",
                color="#FF6B6B",
                filepath=filepath,
                rolling=rolling,
            )

            assert filepath.exists()
