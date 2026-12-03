# Philips-RT-Hexadecimal-Ultrasound
Ultra-high-resolution diagnostic ultrasound architecture utilizing 16-state (0.0V–1.0V) hexadecimal analog front-end quantization and real-time embedded NVIDIA CUDA beamforming prior to host PC ingestion.

The repository contains a complete software and hardware engineering architecture for the **Philips-RT Hexadecimal Ultrasound Platform**, which replaces binary ADCs with 16-state hexadecimal analog front-end quantization streamed via PCIe Gen 5 DMA into NVIDIA GPUs for real-time beamforming.

Key Components & Structure

-   **Core Code & HAL**: Includes `compile_ultrasound_build.py`, `us_hex_beamformer.py`, `us_nvidia_pcie_bridge.py`, and `rt_us_hardware_hal.py` (IEC 60601-2-37 and FDA Track 3 compliant).
-   **Hardware & CAD Models**: Includes `philips_rt_ultrasound.scad` and KiCad PCB netlists for probe housing and compute carts.
-   **Configuration & Governance**: Includes `clinical_site_config.json`, HIPAA compliance (`DATA_PRIVACY_AND_BORDER.md`), and export controls (`EXPORT_CONTROL.md`).

Quick Start

bash

```
git clone https://github.com
cd Philips-RT-Hexadecimal-Ultrasound
pip install -r requirements.txt
python compile_ultrasound_build.py

```

Use code with caution.
