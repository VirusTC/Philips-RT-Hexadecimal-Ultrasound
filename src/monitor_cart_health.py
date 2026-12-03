#!/usr/bin/env python3
"""
Biomedical Engineering Diagnostic CLI & Live Health Monitor
for Philips-RT Hexadecimal Ultrasound Cart (UW Medicine Deployment).
Reports anonymized hardware telemetry only (Zero-PHI compliant):
  - Embedded NVIDIA GPU thermals, VRAM & power draw (via nvidia-smi)
  - Transducer piezo element yield, lens temperature & FDA Track 3 MI/TI limits
  - 16-State Hex Touchscreen / physical console register state
  - UW Medicine / VirusTC Cloud PACS TCP reachability & local DICOM spool queue

Copyright (c) 2026 Revolutionary Technology Company. All rights reserved.
"""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import socket
import subprocess
import time

from hex_clinical_console import PhilipsRTClinicalConsole
from rt_us_hardware_hal import RTUltrasoundHardwareHAL


def query_nvidia_gpu_telemetry() -> dict:
    """Queries embedded NVIDIA GPU thermals, memory, and power via nvidia-smi."""
    try:
        cmd = [
            "nvidia-smi",
            "--query-gpu=name,temperature.gpu,utilization.gpu,memory.used,memory.total,power.draw",
            "--format=csv,noheader,nounits",
        ]
        out = subprocess.check_output(cmd, stderr=subprocess.DEVNULL, text=True).strip()
        first_gpu = out.splitlines()[0].split(", ")
        return {
            "available": True,
            "gpu_name": first_gpu[0],
            "temp_c": float(first_gpu[1]),
            "utilization_pct": float(first_gpu[2]),
            "vram_used_mb": float(first_gpu[3]),
            "vram_total_mb": float(first_gpu[4]),
            "power_draw_w": float(first_gpu[5]),
            "thermal_status": "NOMINAL" if float(first_gpu[1]) < 82.0 else "WARNING_HIGH_TEMP",
        }
    except Exception:
        return {
            "available": False,
            "gpu_name": "CPU_NUMPY_FALLBACK_MODE",
            "temp_c": None,
            "utilization_pct": None,
            "vram_used_mb": 0.0,
            "vram_total_mb": 0.0,
            "power_draw_w": 0.0,
            "thermal_status": "NO_GPU_DETECTED",
        }


def check_pacs_and_spool(routing_cfg: dict, timeout_sec: float = 1.5) -> dict:
    """Checks PACS TCP port reachability and counts queued .dcm files in spool."""
    host = routing_cfg["pacs_host_ip"]
    port = int(routing_cfg["pacs_port"])
    spool_dir = Path(routing_cfg["local_spool_dir"])

    queued_files = list(spool_dir.glob("*.dcm")) if spool_dir.exists() else []
    reachable = False
    latency_ms = None

    if routing_cfg.get("enabled", False):
        t0 = time.perf_counter()
        try:
            with socket.create_connection((host, port), timeout=timeout_sec):
                reachable = True
                latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        except OSError:
            reachable = False

    return {
        "pacs_enabled": routing_cfg.get("enabled", False),
        "station_ae_title": routing_cfg["station_ae_title"],
        "target_pacs": f"{routing_cfg['pacs_ae_title']}@{host}:{port}",
        "tls_1_3_enforced": routing_cfg.get("tls_security", {}).get("use_tls", False),
        "vlan_mtu_bytes": routing_cfg.get("vlan_mtu_bytes", 1500),
        "pacs_tcp_reachable": reachable,
        "tcp_ping_ms": latency_ms,
        "spool_dir": str(spool_dir),
        "queued_dicom_studies": len(queued_files),
    }


def collect_full_diagnostic(cfg: dict, hal: RTUltrasoundHardwareHAL, console: PhilipsRTClinicalConsole) -> dict:
    return {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "facility_id": cfg["facility_id"],
        "oem_partner": cfg["oem_partner"],
        "probe_id": cfg["transducer_parameters"]["probe_id"],
        "clinical_safety_hal": hal.run_clinical_safety_audit(),
        "embedded_nvidia_gpu": query_nvidia_gpu_telemetry(),
        "hex_console_state": console.get_beamformer_parameters(),
        "pacs_routing_status": check_pacs_and_spool(cfg["pacs_dicom_routing"]),
    }


def render_terminal_dashboard(report: dict) -> None:
    hal = report["clinical_safety_hal"]
    gpu = report["embedded_nvidia_gpu"]
    ui = report["hex_console_state"]
    pacs = report["pacs_routing_status"]

    print("\033[2J\033[H", end="")  # Clear screen for live watch mode
    print("==========================================================================")
    print(f" PHILIPS-RT HEXADECIMAL ULTRASOUND — BIOMEDICAL DIAGNOSTIC MONITOR")
    print(f" Facility: {report['facility_id']} | Probe: {report['probe_id']}")
    print(f" Timestamp (UTC): {report['timestamp_utc']}")
    print("==========================================================================")

    print("\n[1] FDA TRACK 3 & IEC 60601-2-37 ACOUSTIC / PROBE SAFETY")
    print(f"  Safety Interlock : {hal['safety_status']} (HV Pulser Enabled: {hal['tx_hv_enabled']})")
    print(f"  Piezo Array Yield: {hal['active_piezo_channels']}/{hal['total_piezo_channels']} channels active")
    print(f"  Probe Lens Temp  : {hal['probe_lens_temp_c']} C  (IEC Limit: <= 43.0 C)")
    print(f"  Acoustic Indices : MI = {hal['mechanical_index_mi']} (<= 1.9) | TI = {hal['thermal_index_ti']} (<= 6.0)")

    print("\n[2] EMBEDDED NVIDIA COMPUTE SLED (FRONT-END BEAMFORMER)")
    print(f"  Compute Device   : {gpu['gpu_name']} [{gpu['thermal_status']}]")
    if gpu["available"]:
        print(f"  GPU Temp / Load  : {gpu['temp_c']} C | {gpu['utilization_pct']}% Util | {gpu['power_draw_w']} W")
        print(f"  VRAM Allocation  : {gpu['vram_used_mb']:.0f} MB / {gpu['vram_total_mb']:.0f} MB")

    print("\n[3] 16-STATE HEX TOUCHSCREEN & TACTILE CONSOLE REGISTERS")
    regs = ui["hex_registers_v"]
    print(f"  Mode / State     : {ui['imaging_mode']} | Frozen: {ui['frozen']}")
    print(f"  Acoustic Params  : Gain = {ui['gain_db']} dB | Depth = {ui['max_depth_mm']} mm | Focus = {ui['focal_depth_mm']} mm")
    print(f"  0.0V-1.0V Rails  : Gain={regs['gain_v']:.4f}V | Depth={regs['depth_v']:.4f}V | Focus={regs['focus_v']:.4f}V")

    print("\n[4] UW MEDICINE / VIRUSTC CLOUD PACS QUEUE & NETWORK")
    reach_str = f"ONLINE ({pacs['tcp_ping_ms']} ms)" if pacs["pacs_tcp_reachable"] else "OFFLINE / SPOOLING LOCALLY"
    print(f"  Station -> PACS  : {pacs['station_ae_title']} -> {pacs['target_pacs']}")
    print(f"  Link Status      : {reach_str} | mTLS 1.3: {pacs['tls_1_3_enforced']} | MTU: {pacs['vlan_mtu_bytes']}")
    print(f"  Local Spool Queue: {pacs['queued_dicom_studies']} pending .dcm studies ({pacs['spool_dir']})")
    print("==========================================================================")


def main() -> None:
    parser = argparse.ArgumentParser(description="Biomedical health monitor for Philips-RT Ultrasound Cart.")
    parser.add_argument("--config", default="clinical_site_config.json", help="Path to clinical_site_config.json")
    parser.add_argument("--json", action="store_true", help="Output single JSON diagnostic snapshot")
    parser.add_argument("--watch", type=float, default=0.0, help="Refresh interval in seconds (e.g., 2.0)")
    args = parser.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    hal = RTUltrasoundHardwareHAL(num_channels=cfg["transducer_parameters"]["num_elements"])
    console = PhilipsRTClinicalConsole()

    if args.json:
        report = collect_full_diagnostic(cfg, hal, console)
        print(json.dumps(report, indent=2))
        return

    if args.watch > 0:
        try:
            while True:
                report = collect_full_diagnostic(cfg, hal, console)
                render_terminal_dashboard(report)
                time.sleep(args.watch)
        except KeyboardInterrupt:
            print("\n[INFO] Exiting biomedical diagnostic monitor.")
    else:
        report = collect_full_diagnostic(cfg, hal, console)
        render_terminal_dashboard(report)


if __name__ == "__main__":
    main()
