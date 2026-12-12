"""Physically realistic IoT sensor log simulator for Shandong PV + Storage stations.

Models seasonal diurnal irradiance (sunrise ~07:10, sunset ~17:00 in winter,
0.0 W/m2 strictly at night), DC/AC inverter conversion efficiency, 4-channel MPPT
string currents (including realistic partial-shading dispersion), and ESS peak-shaving
SOC cycles, plus controlled dirty hardware frames for cleaning validation.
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
    """Return a realistic seasonal solar irradiance factor in [0.0, 1.0] for Shandong (35°N)."""
    hour = dt.hour + dt.minute / 60.0
    # Winter (Nov-Feb): shorter day 07:10 - 17:00, lower peak sun elevation (~0.66)
    if dt.month in (11, 12, 1, 2):
        sunrise, sunset, seasonal_peak = 7.15, 17.0, 0.66
    elif dt.month in (5, 6, 7, 8):
        sunrise, sunset, seasonal_peak = 5.2, 19.3, 0.96
    else:
        sunrise, sunset, seasonal_peak = 6.2, 18.2, 0.82

    if hour <= sunrise or hour >= sunset:
        return 0.0
    angle = ((hour - sunrise) / (sunset - sunrise)) * math.pi
    return max(0.0, (math.sin(angle) ** 1.35) * seasonal_peak)


def _ess_schedule(dt: datetime, rand: random.Random) -> tuple[str, float, float]:
    """Return (charge_state, load_ratio, soc_pct) following Shandong time-of-use tariff."""
    hour = dt.hour + dt.minute / 60.0
    if 0.0 <= hour < 6.5:
        # Valley off-peak charging
        soc = round(min(94.0, 28.0 + (hour / 6.5) * 62.0 + rand.uniform(-2.0, 2.0)), 1)
        return "charging", rand.uniform(0.32, 0.55), soc
    if 10.5 <= hour < 14.5:
        # Midday PV surplus absorption
        soc = round(min(96.0, 72.0 + ((hour - 10.5) / 4.0) * 20.0 + rand.uniform(-1.5, 1.5)), 1)
        return "charging", rand.uniform(0.25, 0.45), soc
    if 17.5 <= hour < 22.0:
        # Evening peak shaving discharge
        soc = round(max(22.0, 88.0 - ((hour - 17.5) / 4.5) * 56.0 + rand.uniform(-2.0, 2.0)), 1)
        return "discharging", rand.uniform(0.45, 0.72), soc
    # Standby / float
    soc = round(rand.uniform(58.0, 76.0), 1)
    return "standby", rand.uniform(0.02, 0.06), soc


def generate_batch_records(
    timestamp: datetime | None = None,
    interval_minutes: int = 30,
    dirty_ratio: float = 0.12,
    rng: random.Random | None = None,
) -> list[dict[str, Any]]:
    """Generate one reporting cycle of raw sensor frames across all 16 station devices."""
    rand = rng or random.Random()
    now = (timestamp or datetime.now(CN_TZ)).astimezone(CN_TZ).replace(microsecond=0)
    solar = _solar_factor(now)
    cloud_noise = rand.uniform(0.88, 1.04) if solar > 0 else 0.0
    effective_solar = min(1.0, solar * cloud_noise)

    records: list[dict[str, Any]] = []

    for idx, dev in enumerate(STATION_DEVICES):
        dev_id = dev["device_id"]
        dev_type = dev["device_type"]
        rated = float(dev["rated_power_kw"])
        uid = f"{dev_id}-{now.strftime('%Y%m%d%H%M%S')}"

        if dev_type == "weather":
            # Strictly 0.0 W/m2 at night
            irradiance = round(effective_solar * 950.0, 1) if effective_solar > 0 else 0.0
            base_temp = 2.5 if now.month in (12, 1, 2) else 16.0
            ambient_temp = round(base_temp + effective_solar * 11.5 + rand.uniform(-1.0, 1.0), 1)
            wind = round(max(0.6, rand.uniform(1.5, 6.4)), 2)
            records.append(
                {
                    "record_uid": uid,
                    "device_id": dev_id,
                    "ts": now.isoformat(),
                    "power_kw": 0.0,
                    "energy_kwh": 0.0,
                    "voltage_a": 220.0,
                    "voltage_b": 220.0,
                    "voltage_c": 220.0,
                    "current_a": 0.4,
                    "current_b": 0.4,
                    "current_c": 0.4,
                    "power_factor": 0.99,
                    "frequency_hz": round(50.0 + rand.uniform(-0.03, 0.03), 2),
                    "temperature_c": ambient_temp,
                    "dc_voltage_v": 24.0,
                    "dc_current_a": 0.2,
                    "conversion_eff_pct": 0.0,
                    "irradiance_wm2": irradiance,
                    "wind_speed_ms": wind,
                }
            )
            continue

        dc_voltage_v = 0.0
        dc_current_a = 0.0
        conv_eff = 0.0
        mppt_strings: list[float] | None = None
        soc_pct: float | None = None
        charge_state: str | None = None

        if dev_type == "storage":
            charge_state, load_factor, soc_pct = _ess_schedule(now, rand)
            power_kw = round(rated * load_factor, 2)
            # Only discharging contributes positive grid generation energy
            energy_kwh = round(power_kw * (interval_minutes / 60.0), 3) if charge_state == "discharging" else 0.0
            dc_voltage_v = round(768.0 + (soc_pct - 50.0) * 0.9 + rand.uniform(-2.0, 2.0), 1)
            dc_current_a = round((power_kw * 1000.0) / max(dc_voltage_v, 1.0), 2)
            conv_eff = round(rand.uniform(96.4, 97.6), 2) if power_kw > 10 else 0.0
            temp_c = round(23.0 + load_factor * 14.0 + rand.uniform(-1.2, 1.8), 1)
        else:
            # PV inverter & DC combiner
            if effective_solar > 0.01:
                load_factor = effective_solar * rand.uniform(0.80, 0.92)
                if dev_id == "INV-JN-03":
                    load_factor *= 0.93
                power_kw = round(rated * load_factor, 2)
                energy_kwh = round(power_kw * (interval_minutes / 60.0), 3)
                conv_eff = round(rand.uniform(98.1, 98.7), 2)
                dc_voltage_v = round(640.0 + effective_solar * 135.0 + rand.uniform(-8.0, 8.0), 1)
                dc_power_w = (power_kw * 1000.0) / (conv_eff / 100.0)
                dc_current_a = round(dc_power_w / max(dc_voltage_v, 1.0), 2)

                if dev_type == "inverter":
                    per_str = round(dc_current_a / 4.0, 2)
                    s1 = round(max(0.0, per_str + rand.uniform(-0.4, 0.4)), 2)
                    s2 = round(max(0.0, per_str + rand.uniform(-0.4, 0.4)), 2)
                    s3 = round(max(0.0, per_str + rand.uniform(-0.4, 0.4)), 2)
                    # INV-JN-03 MPPT4 has slight shading/soiling degradation (~24% lower)
                    s4_mult = 0.75 if dev_id == "INV-JN-03" else 1.0
                    s4 = round(max(0.0, per_str * s4_mult + rand.uniform(-0.3, 0.3)), 2)
                    mppt_strings = [s1, s2, s3, s4]
                temp_c = round(14.0 + load_factor * 42.0 + rand.uniform(-1.5, 2.5), 1)
                if dev_id == "INV-JN-05" and effective_solar > 0.45 and rand.random() < 0.25:
                    temp_c = round(rand.uniform(67.2, 71.5), 1)
            else:
                # Nighttime inverter standby
                power_kw = 0.0
                energy_kwh = 0.0
                dc_voltage_v = 0.0
                dc_current_a = 0.0
                conv_eff = 0.0
                mppt_strings = [0.0, 0.0, 0.0, 0.0] if dev_type == "inverter" else None
                temp_c = round(8.5 + rand.uniform(-1.5, 1.5), 1)

        base_v = 382.0 + rand.uniform(-5.0, 6.5)
        if dev_id == "INV-JN-02" and rand.random() < 0.08:
            base_v = round(rand.uniform(413.0, 419.5), 1)

        va = round(base_v + rand.uniform(-1.8, 1.8), 1)
        vb = round(base_v + rand.uniform(-1.8, 1.8), 1)
        vc = round(base_v + rand.uniform(-1.8, 1.8), 1)

        pf = round(rand.uniform(0.965, 0.996), 3) if power_kw > 0 else 0.99
        if dev_id == "CMB-JN-01" and power_kw > 0 and rand.random() < 0.08:
            pf = round(rand.uniform(0.85, 0.89), 3)

        base_i = (power_kw * 1000.0) / (math.sqrt(3) * max(base_v, 1.0) * pf) if power_kw > 0 else 0.0
        ia = round(max(0.0, base_i + rand.uniform(-1.0, 1.0)), 2)
        ib = round(max(0.0, base_i + rand.uniform(-1.0, 1.0)), 2)
        ic = round(max(0.0, base_i + rand.uniform(-1.0, 1.0)), 2)
        freq = round(50.0 + rand.uniform(-0.06, 0.06), 2)

        # Mix vendor format aliases & unit strings to exercise real cleaning pipeline
        if idx % 3 == 0:
            rec: dict[str, Any] = {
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
                "freq": f"{freq}Hz",
                "module_temp": f"{temp_c}C",
                "v_dc": f"{dc_voltage_v}V",
                "i_dc": f"{dc_current_a}A",
                "eff": conv_eff,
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
                "dc_voltage_v": dc_voltage_v,
                "dc_current_a": dc_current_a,
                "conversion_eff_pct": conv_eff,
            }

        if mppt_strings is not None:
            rec["mppt_strings"] = mppt_strings
        if soc_pct is not None:
            rec["soc_pct"] = soc_pct
            rec["charge_state"] = charge_state

        records.append(rec)

    # Inject controlled dirty hardware frames
    dirty_count = max(1, int(round(len(records) * dirty_ratio))) if dirty_ratio > 0 else 0
    dirty_templates: list[dict[str, Any]] = [
        {"frame_id": f"BAD-MISS-{now.strftime('%H%M%S')}", "ts": now.isoformat(), "pwr": "124.5 kW"},
        {
            "record_uid": f"BAD-RANGE-{now.strftime('%H%M%S')}",
            "device_id": "INV-JN-01",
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
        {
            "record_uid": f"BAD-FMT-{now.strftime('%H%M%S')}",
            "device_id": "INV-LY-01",
            "ts": "2026-99-99 25:61:00",
            "power_kw": "Modbus_CRC_ERR",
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
