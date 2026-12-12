"""IoT sensor log simulator for the new energy power station.

Generates realistic photovoltaic, combiner, energy storage, and weather station
telemetry frames along with intentional dirty records (missing fields, spikes,
duplicates, malformed values) to exercise the cleaning pipeline.
"""

from __future__ import annotations

import json
import math
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from pipeline.schema import STATION_DEVICES

CN_TZ = timezone(timedelta(hours=8))


def _solar_factor(dt: datetime) -> float:
    """Return a smooth diurnal solar irradiance curve in [0.0, 1.0]."""
    hour = dt.hour + dt.minute / 60.0
    if hour < 6.0 or hour > 19.0:
        return 0.0
    # Peak around 12:30
    angle = ((hour - 6.0) / 13.0) * math.pi
    return max(0.0, math.sin(angle) ** 1.25)


def generate_batch_records(
    timestamp: datetime | None = None,
    interval_minutes: int = 15,
    dirty_ratio: float = 0.12,
    rng: random.Random | None = None,
) -> list[dict[str, Any]]:
    """Generate one reporting cycle of raw sensor logs across all station devices."""
    rand = rng or random.Random()
    now = (timestamp or datetime.now(CN_TZ)).astimezone(CN_TZ).replace(microsecond=0)
    solar = _solar_factor(now)
    cloud_noise = rand.uniform(0.86, 1.05)
    effective_solar = min(1.0, solar * cloud_noise)

    records: list[dict[str, Any]] = []

    for idx, dev in enumerate(STATION_DEVICES):
        dev_id = dev["device_id"]
        dev_type = dev["device_type"]
        rated = float(dev["rated_power_kw"])
        uid = f"{dev_id}-{now.strftime('%Y%m%d%H%M%S')}"

        if dev_type == "weather":
            irradiance = round(effective_solar * 980.0 + rand.uniform(0, 18.0), 1)
            ambient_temp = round(14.0 + effective_solar * 18.0 + rand.uniform(-1.5, 1.5), 1)
            wind = round(max(0.4, rand.uniform(1.8, 7.6)), 2)
            rec: dict[str, Any] = {
                "record_uid": uid,
                "device_id": dev_id,
                "ts": now.isoformat(),
                "power_kw": 0.0,
                "energy_kwh": 0.0,
                "voltage_a": 220.0,
                "voltage_b": 220.0,
                "voltage_c": 220.0,
                "current_a": 0.5,
                "current_b": 0.5,
                "current_c": 0.5,
                "power_factor": 0.99,
                "frequency_hz": round(50.0 + rand.uniform(-0.04, 0.04), 2),
                "temperature_c": ambient_temp,
                "irradiance_wm2": irradiance,
                "wind_speed_ms": wind,
            }
            records.append(rec)
            continue

        # Simulate realistic power output by device type
        if dev_type == "storage":
            # Storage supports evening/morning peak shaving even when solar is low
            load_factor = rand.uniform(0.35, 0.72) if effective_solar < 0.25 else rand.uniform(0.18, 0.45)
        else:
            # PV inverter & combiner follow solar curve; keep mild standby floor during daytime
            load_factor = effective_solar * rand.uniform(0.76, 0.94)
            if dev_id == "INV-B03":
                # Keep one inverter slightly warmer / occasionally near warning threshold
                load_factor *= 0.92

        power_kw = round(rated * load_factor, 2)
        energy_kwh = round(power_kw * (interval_minutes / 60.0), 3)

        # Three-phase voltage around 380V (slightly elevated on INV-A02 occasionally)
        base_v = 382.0 + rand.uniform(-6.0, 8.0)
        if dev_id == "INV-A02" and rand.random() < 0.12:
            base_v = round(rand.uniform(413.0, 421.0), 1)

        va = round(base_v + rand.uniform(-2.2, 2.2), 1)
        vb = round(base_v + rand.uniform(-2.2, 2.2), 1)
        vc = round(base_v + rand.uniform(-2.2, 2.2), 1)

        # Estimate phase current from three-phase power P = sqrt(3) * V * I * pf
        pf = round(rand.uniform(0.95, 0.995), 3)
        if dev_id == "CMB-B01" and rand.random() < 0.08:
            pf = round(rand.uniform(0.84, 0.89), 3)

        base_i = (power_kw * 1000.0) / (math.sqrt(3) * max(base_v, 1.0) * pf) if power_kw > 0 else 0.0
        ia = round(max(0.0, base_i + rand.uniform(-1.5, 1.5)), 2)
        ib = round(max(0.0, base_i + rand.uniform(-1.5, 1.5)), 2)
        ic = round(max(0.0, base_i + rand.uniform(-1.5, 1.5)), 2)

        temp_c = round(26.0 + load_factor * 32.0 + rand.uniform(-2.0, 3.5), 1)
        if dev_id == "INV-B03" and rand.random() < 0.14:
            temp_c = round(rand.uniform(69.0, 74.5), 1)

        freq = round(50.0 + rand.uniform(-0.08, 0.08), 2)

        # Mix vendor format variations to exercise normalization (aliases & unit strings)
        if idx % 3 == 0:
            rec = {
                "frame_id": uid,
                "dev_id": dev_id,
                "report_time": now.strftime("%Y/%m/%d %H:%M:%S"),
                "pwr": f"{power_kw} kW",
                "kwh": energy_kwh,
                "Va": f"{va}V",
                "Vb": f"{vb}V",
                "Vc": f"{vc}V",
                "Ia": f"{ia}A",
                "Ib": f"{ib}A",
                "Ic": f"{ic}A",
                "pf": pf,
                "freq": freq,
                "module_temp": f"{temp_c}C",
            }
        else:
            rec = {
                "record_uid": uid,
                "device_id": dev_id,
                "ts": now.isoformat(),
                "power_kw": power_kw,
                "energy_kwh": energy_kwh,
                "voltage_a": va,
                "voltage_b": vb,
                "voltage_c": vc,
                "current_a": ia,
                "current_b": ib,
                "current_c": ic,
                "power_factor": pf,
                "frequency_hz": freq,
                "temperature_c": temp_c,
            }
        records.append(rec)

    # Inject controlled dirty records for pipeline validation
    dirty_count = max(1, int(round(len(records) * dirty_ratio))) if dirty_ratio > 0 else 0
    dirty_templates: list[dict[str, Any]] = [
        # 1. Missing required device_id
        {"record_uid": f"BAD-MISS-{now.strftime('%H%M%S')}", "ts": now.isoformat(), "power_kw": 120.0},
        # 2. Out-of-range voltage & negative energy
        {
            "record_uid": f"BAD-RANGE-{now.strftime('%H%M%S')}",
            "device_id": "INV-A01",
            "ts": now.isoformat(),
            "power_kw": 320.0,
            "energy_kwh": -15.4,
            "voltage_a": 999.9,
            "voltage_b": 380.0,
            "voltage_c": 380.0,
            "current_a": 400.0,
            "current_b": 400.0,
            "current_c": 400.0,
            "power_factor": 0.98,
            "frequency_hz": 50.0,
            "temperature_c": 45.0,
        },
        # 3. Invalid numeric string / corrupted sensor frame
        {
            "record_uid": f"BAD-FMT-{now.strftime('%H%M%S')}",
            "device_id": "INV-B01",
            "ts": "NOT_A_TIMESTAMP",
            "power_kw": "ERR_NaN",
            "energy_kwh": 10.0,
            "voltage_a": 380.0,
            "voltage_b": 380.0,
            "voltage_c": 380.0,
            "current_a": 100.0,
            "current_b": 100.0,
            "current_c": 100.0,
            "power_factor": 0.97,
            "frequency_hz": 50.0,
            "temperature_c": 42.0,
        },
        # 4. Duplicate frame of the first valid record
        dict(records[0]),
    ]

    for i in range(dirty_count):
        records.append(dirty_templates[i % len(dirty_templates)])

    return records


def write_raw_jsonl(records: list[dict[str, Any]], output_path: Path) -> Path:
    """Persist raw sensor records as JSON Lines."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as fh:
        for item in records:
            fh.write(json.dumps(item, ensure_ascii=False) + "\n")
    return output_path
