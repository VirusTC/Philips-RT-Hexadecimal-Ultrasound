#!/usr/bin/env python3
"""
16-State (0.0V-1.0V, 0.0625V step) Hexadecimal Acoustic Beamformer
with NVIDIA CuPy GPU acceleration for Philips-RT Ultra-High-Resolution Ultrasound.
Copyright (c) 2026 Revolutionary Technology Company. All rights reserved.
"""

import math
try:
    import cupy as xp
    GPU_ENABLED = True
except ImportError:
    import numpy as xp
    GPU_ENABLED = False

HEX_STATES = 16
HEX_STEP_V = 1.0 / HEX_STATES                 # 0.0625 V per state
PHASE_STEP_RAD = (2.0 * math.pi) / HEX_STATES # 22.5 deg per state
C_TISSUE_M_S = 1540.0                         # Average soft tissue speed of sound


def quantize_phase_to_hex_volts(phase_rad):
    """Wrap acoustic phase delay to [0, 2*pi) and quantize to 0.0V-1.0V (16 states)."""
    wrapped = xp.mod(phase_rad, 2.0 * math.pi)
    state_idx = xp.round(wrapped / PHASE_STEP_RAD) % HEX_STATES
    return state_idx * HEX_STEP_V


def compute_tx_focus_voltages(
    num_elements: int,
    pitch_mm: float,
    center_freq_mhz: float,
    steer_deg: float,
    focal_depth_mm: float,
    apodization: str = "HANNING",
):
    """
    Computes 16-state hex transmit delay and apodization voltages for linear/phased probes.
    Returns (hex_phase_volts, hex_gain_volts) in {0.0000, 0.0625, ..., 0.9375} V.
    """
    freq_hz = center_freq_mhz * 1e6
    pitch_m = pitch_mm * 1e-3
    focal_m = focal_depth_mm * 1e-3
    theta = math.radians(steer_deg)

    idx = xp.arange(num_elements, dtype=xp.float32) - (num_elements - 1) / 2.0
    x_elem = idx * pitch_m

    # Near-field spherical + steered time-of-flight delay (seconds)
    xf = focal_m * math.sin(theta)
    zf = focal_m * math.cos(theta)
    dist = xp.sqrt((x_elem - xf) ** 2 + zf ** 2)
    tof_sec = (focal_m - dist) / C_TISSUE_M_S

    phase_rad = 2.0 * math.pi * freq_hz * tof_sec
    hex_phase_v = quantize_phase_to_hex_volts(phase_rad)

    if apodization == "HANNING":
        weights = 0.5 - 0.5 * xp.cos(2.0 * math.pi * xp.arange(num_elements) / (num_elements - 1))
    else:
        weights = xp.ones(num_elements, dtype=xp.float32)

    gain_states = xp.clip(xp.round(weights * (HEX_STATES - 1)), 1, HEX_STATES - 1)
    hex_gain_v = gain_states * HEX_STEP_V

    return hex_phase_v, hex_gain_v


def dynamic_receive_das_gpu(
    iq_channel_data,
    pitch_mm: float,
    sample_rate_mhz: float,
    depth_grid_mm,
    lateral_grid_mm,
):
    """
    Executes pixel-by-pixel Dynamic Receive Delay-and-Sum (DAS) directly inside
    NVIDIA GPU VRAM prior to host PC transfer, eliminating focal-zone blur.
    iq_channel_data shape: (num_elements, num_samples) complex64 on GPU.
    """
    num_elements, num_samples = iq_channel_data.shape
    pitch_m = pitch_mm * 1e-3
    fs_hz = sample_rate_mhz * 1e6

    elem_x = (xp.arange(num_elements, dtype=xp.float32) - (num_elements - 1) / 2.0) * pitch_m
    z_m = depth_grid_mm[:, None, None] * 1e-3   # (Nz, 1, 1)
    x_m = lateral_grid_mm[None, :, None] * 1e-3 # (1, Nx, 1)
    ex_m = elem_x[None, None, :]                # (1, 1, Ne)

    # Round-trip acoustic time-of-flight per pixel per element
    rx_dist = xp.sqrt((x_m - ex_m) ** 2 + z_m ** 2)
    total_tof = (z_m + rx_dist) / C_TISSUE_M_S
    sample_idx = xp.clip(xp.round(total_tof * fs_hz).astype(xp.int32), 0, num_samples - 1)

    # Gather & coherently sum across all elements in VRAM
    beamformed = xp.zeros((depth_grid_mm.size, lateral_grid_mm.size), dtype=xp.complex64)
    for e in range(num_elements):
        beamformed += iq_channel_data[e, sample_idx[:, :, e]]

    # Envelope detection + log compression for ultra-clear grayscale dynamic range
    envelope = xp.abs(beamformed)
    envelope_norm = envelope / (xp.max(envelope) + 1e-9)
    b_mode_db = 20.0 * xp.log10(envelope_norm + 1e-4)
    return b_mode_db
