#!/usr/bin/env python3
"""
Dual-Input Clinical Console Controller for Philips-RT Hexadecimal Ultrasound.
Unifies the 16-State (0.0V-1.0V, 0.0625V step) Hexadecimal Touchscreen with
physical 16-detent rotary knobs, TGC sliders, and sealed tactile pushbuttons.
Copyright (c) 2026 Revolutionary Technology Company. All rights reserved.
"""

from dataclasses import dataclass, field
import math

HEX_STATES = 16
HEX_STEP_V = 1.0 / HEX_STATES  # 0.0625 V per discrete state


def quantize_to_hex_state(voltage: float) -> tuple[int, float]:
    """Clamps analog 0.0V-1.0V input to nearest discrete 16-state hex level."""
    clamped = max(0.0, min(0.9375, voltage))
    state = int(round(clamped / HEX_STEP_V))
    return state, round(state * HEX_STEP_V, 4)


@dataclass
class ConsoleHexState:
    # 16-state (0x0..0xF) registers shared by Hex Touchscreen & Physical Knobs
    gain_hex_v: float = 0.5000         # State 0x8 (50 dB baseline)
    depth_hex_v: float = 0.2500        # State 0x4 (~40 mm depth)
    focal_zone_hex_v: float = 0.2500   # State 0x4 (~25 mm focus)
    cineloop_hex_v: float = 0.0000     # State 0x0 (live frame)
    tgc_curve_v: list[float] = field(default_factory=lambda: [0.5000] * 6)

    # Tactile / Touch Mode Flags
    frozen: bool = False
    imaging_mode: str = "B_MODE"       # B_MODE | COLOR_DOPPLER | HARMONIC_ULTRA
    active_preset: str = "VASCULAR_12MHZ"
    last_input_source: str = "INIT"


class PhilipsRTClinicalConsole:
    """Arbitrates inputs between the Hex Touchscreen and physical knobs/buttons."""

    def __init__(self):
        self.state = ConsoleHexState()

    def handle_hex_touchscreen_event(self, control_id: str, touch_voltage_v: float) -> dict:
        """
        Processes direct 0.0V-1.0V hexadecimal voltage signals from the RT Hex Touchscreen.
        """
        state_idx, clean_v = quantize_to_hex_state(touch_voltage_v)
        self.state.last_input_source = f"HEX_TOUCHSCREEN (0x{state_idx:X} / {clean_v:.4f}V)"

        if control_id == "TOUCH_GAIN":
            self.state.gain_hex_v = clean_v
        elif control_id == "TOUCH_DEPTH":
            self.state.depth_hex_v = clean_v
        elif control_id == "TOUCH_FOCUS":
            self.state.focal_zone_hex_v = clean_v
        elif control_id == "TOUCH_CINELOOP" and self.state.frozen:
            self.state.cineloop_hex_v = clean_v
        elif control_id == "TOUCH_FREEZE_BTN":
            self.state.frozen = not self.state.frozen
        elif control_id == "TOUCH_MODE_DOPPLER":
            self.state.imaging_mode = "COLOR_DOPPLER" if self.state.imaging_mode == "B_MODE" else "B_MODE"

        return self.get_beamformer_parameters()

    def handle_physical_knob_detent(self, knob_name: str, delta_detents: int) -> dict:
        """
        Processes physical 16-detent rotary encoder clicks (+1 / -1 detent = +/- 0.0625V)
        for physicians operating without touching the screen.
        """
        self.state.last_input_source = f"PHYSICAL_KNOB ({knob_name}: {delta_detents:+d} steps)"

        def step_voltage(current_v: float) -> float:
            cur_state = int(round(current_v / HEX_STEP_V))
            new_state = max(0, min(HEX_STATES - 1, cur_state + delta_detents))
            return round(new_state * HEX_STEP_V, 4)

        if knob_name == "KNOB_GAIN":
            self.state.gain_hex_v = step_voltage(self.state.gain_hex_v)
        elif knob_name == "KNOB_DEPTH":
            self.state.depth_hex_v = step_voltage(self.state.depth_hex_v)
        elif knob_name == "KNOB_FOCUS":
            self.state.focal_zone_hex_v = step_voltage(self.state.focal_zone_hex_v)
        elif knob_name == "KNOB_CINELOOP" and self.state.frozen:
            self.state.cineloop_hex_v = step_voltage(self.state.cineloop_hex_v)

        return self.get_beamformer_parameters()

    def handle_physical_button(self, button_name: str) -> dict:
        """Processes sealed silicone tactile button presses on the cart console."""
        self.state.last_input_source = f"PHYSICAL_BUTTON ({button_name})"

        if button_name == "BTN_FREEZE":
            self.state.frozen = not self.state.frozen
        elif button_name == "BTN_B_MODE":
            self.state.imaging_mode = "B_MODE"
        elif button_name == "BTN_DOPPLER":
            self.state.imaging_mode = "COLOR_DOPPLER"
        elif button_name == "BTN_HARMONIC":
            self.state.imaging_mode = "HARMONIC_ULTRA"

        return self.get_beamformer_parameters()

    def get_beamformer_parameters(self) -> dict:
        """Translates 0.0V-1.0V hex states into physical ultrasound beamformer settings."""
        gain_db = 20.0 + (self.state.gain_hex_v / 0.9375) * 60.0       # 20 dB to 80 dB
        max_depth_mm = 15.0 + (self.state.depth_hex_v / 0.9375) * 145.0 # 15 mm to 160 mm
        focal_mm = 5.0 + (self.state.focal_zone_hex_v / 0.9375) * (max_depth_mm - 10.0)

        return {
            "frozen": self.state.frozen,
            "imaging_mode": self.state.imaging_mode,
            "gain_db": round(gain_db, 1),
            "max_depth_mm": round(max_depth_mm, 1),
            "focal_depth_mm": round(focal_mm, 1),
            "hex_registers_v": {
                "gain_v": self.state.gain_hex_v,
                "depth_v": self.state.depth_hex_v,
                "focus_v": self.state.focal_zone_hex_v,
            },
            "last_input": self.state.last_input_source,
        }
