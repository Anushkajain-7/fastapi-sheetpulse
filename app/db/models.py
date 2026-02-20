"""SQLAlchemy ORM models for SheetPulse."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Column, Integer, String, Float, Boolean, Text, DateTime, ForeignKey,
    UniqueConstraint
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class Location(Base):
    __tablename__ = "locations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(120), unique=True, nullable=False)
    lat = Column(Float, nullable=False)
    lon = Column(Float, nullable=False)
    timezone = Column(String(60), default="Asia/Kolkata")
    enabled = Column(Boolean, default=True)

    raw_weather = relationship("RawWeather", back_populates="location", cascade="all,delete")
    weather_points = relationship("WeatherPoint", back_populates="location", cascade="all,delete")
    aggregates = relationship("Aggregate", back_populates="location", cascade="all,delete")
    anomalies = relationship("Anomaly", back_populates="location", cascade="all,delete")

    def __repr__(self):
        return f"<Location {self.name} ({self.lat}, {self.lon})>"


class RawWeather(Base):
    __tablename__ = "raw_weather"

    id = Column(Integer, primary_key=True, autoincrement=True)
    location_id = Column(Integer, ForeignKey("locations.id"), nullable=False)
    fetched_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    raw_json = Column(Text, nullable=False)

    location = relationship("Location", back_populates="raw_weather")


class WeatherPoint(Base):
    __tablename__ = "weather_points"

    id = Column(Integer, primary_key=True, autoincrement=True)
    location_id = Column(Integer, ForeignKey("locations.id"), nullable=False)
    timestamp = Column(DateTime, nullable=False)
    temperature = Column(Float)
    humidity = Column(Float)
    precipitation = Column(Float)
    windspeed = Column(Float)

    location = relationship("Location", back_populates="weather_points")

    __table_args__ = (
        UniqueConstraint("location_id", "timestamp", name="uq_loc_ts"),
    )


class Aggregate(Base):
    __tablename__ = "aggregates"

    id = Column(Integer, primary_key=True, autoincrement=True)
    location_id = Column(Integer, ForeignKey("locations.id"), nullable=False)
    window_start = Column(DateTime, nullable=False)
    window_end = Column(DateTime, nullable=False)
    mean_temp = Column(Float)
    median_temp = Column(Float)
    std_temp = Column(Float)
    mean_wind = Column(Float)
    total_precip = Column(Float)
    mean_humidity = Column(Float)

    location = relationship("Location", back_populates="aggregates")


class Anomaly(Base):
    __tablename__ = "anomalies"

    id = Column(Integer, primary_key=True, autoincrement=True)
    location_id = Column(Integer, ForeignKey("locations.id"), nullable=False)
    timestamp = Column(DateTime, nullable=False)
    metric = Column(String(60), nullable=False)
    value = Column(Float, nullable=False)
    z_score = Column(Float, nullable=False)

    location = relationship("Location", back_populates="anomalies")


class SyncLog(Base):
    __tablename__ = "sync_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ran_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    status = Column(String(20), nullable=False)      # ok | error
    rows_written = Column(Integer, default=0)
    error_message = Column(Text, default="")
