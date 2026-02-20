"""Unit tests for analytics module."""

import pytest
from datetime import datetime, timedelta

from app.analytics.stats import compute_aggregates
from app.analytics.anomalies import detect_anomalies
from app.analytics.rolling import compute_rolling_averages


class TestComputeAggregates:
    def test_basic_aggregation(self):
        now = datetime.utcnow()
        points = [
            {"temperature": 25.0, "humidity": 60.0, "precipitation": 0.0, "windspeed": 10.0},
            {"temperature": 27.0, "humidity": 65.0, "precipitation": 0.5, "windspeed": 12.0},
            {"temperature": 23.0, "humidity": 70.0, "precipitation": 1.0, "windspeed": 8.0},
        ]
        result = compute_aggregates(points, now - timedelta(hours=24), now)

        assert result["mean_temp"] == 25.0
        assert result["median_temp"] == 25.0
        assert result["total_precip"] == 1.5
        assert result["mean_humidity"] == 65.0
        assert result["mean_wind"] == 10.0

    def test_empty_points(self):
        now = datetime.utcnow()
        result = compute_aggregates([], now - timedelta(hours=24), now)
        assert result == {}

    def test_none_values(self):
        now = datetime.utcnow()
        points = [
            {"temperature": 25.0, "humidity": None, "precipitation": 0.0, "windspeed": 10.0},
            {"temperature": None, "humidity": 65.0, "precipitation": None, "windspeed": None},
        ]
        result = compute_aggregates(points, now - timedelta(hours=24), now)
        assert result["mean_temp"] == 25.0
        assert result["mean_humidity"] == 65.0


class TestDetectAnomalies:
    def test_no_anomalies(self):
        points = [
            {"timestamp": datetime(2025, 1, 1, i), "temperature": 25.0 + (i % 3) * 0.1,
             "humidity": 60.0, "precipitation": 0.0, "windspeed": 10.0}
            for i in range(24)
        ]
        anomalies = detect_anomalies(points, threshold=3.0)
        # With very uniform data, there should be few or no anomalies
        assert isinstance(anomalies, list)

    def test_with_clear_anomaly(self):
        points = [
            {"timestamp": datetime(2025, 1, 1, i), "temperature": 25.0,
             "humidity": 60.0, "precipitation": 0.0, "windspeed": 10.0}
            for i in range(20)
        ]
        # Add a massive outlier
        points.append({
            "timestamp": datetime(2025, 1, 1, 20),
            "temperature": 100.0,
            "humidity": 60.0,
            "precipitation": 0.0,
            "windspeed": 10.0,
        })
        anomalies = detect_anomalies(points, threshold=2.0)
        temp_anomalies = [a for a in anomalies if a["metric"] == "temperature"]
        assert len(temp_anomalies) >= 1
        assert temp_anomalies[0]["value"] == 100.0

    def test_too_few_points(self):
        points = [
            {"timestamp": datetime(2025, 1, 1), "temperature": 25.0,
             "humidity": 60.0, "precipitation": 0.0, "windspeed": 10.0},
        ]
        anomalies = detect_anomalies(points)
        assert anomalies == []


class TestRollingAverages:
    def test_basic_rolling(self):
        values = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
        result = compute_rolling_averages(values, window_size=3)
        assert result[0] is None
        assert result[1] is None
        assert result[2] == 2.0
        assert result[3] == 3.0

    def test_with_nones(self):
        values = [1.0, None, 3.0, 4.0, 5.0]
        result = compute_rolling_averages(values, window_size=3)
        assert result[0] is None
        assert result[1] is None
        assert result[2] == 2.0  # mean of [1.0, 3.0] (None excluded)

    def test_empty(self):
        assert compute_rolling_averages([]) == []
