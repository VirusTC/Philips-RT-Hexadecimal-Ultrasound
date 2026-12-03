# Data Privacy, Clinical Sovereignty & Cross-Border Governance

**Repository:** `Philips-RT-Hexadecimal-Ultrasound`  
**Organization:** Revolutionary Technology Company (RT)  
**Clinical Deployment Partner:** UW Medicine (Seattle, WA)  
**OEM Hardware Partner:** Philips Healthcare  

---

## 1. Protected Health Information (PHI) & HIPAA Safe Harbor Compliance
This architecture processes real-time diagnostic ultrasound acoustic data at the scanner edge (inside the Philips-RT cart chassis) prior to workstation display or Cloud PACS routing.

* **Zero Cloud Telemetry of Patient Data:** Raw 16-state (`0.0V–1.0V`) hexadecimal channel matrices, beamformed RF/IQ frames, and B-mode DICOM pixel buffers remain strictly confined to local volatile GPU VRAM (`us_nvidia_pcie_bridge.py`) and the hospital's internal clinical network (`10.0.0.0/8`).
* **HIPAA Safe Harbor De-Identification (45 CFR § 164.514(b)(2)):** Any diagnostic sample datasets, calibration phantoms, or acoustic logs exported outside the UW Medicine clinical enclave for engineering analysis or Philips OEM hardware validation must be stripped of all 18 HIPAA identifiers (including DICOM `(0010,0010)` Patient Name, `(0010,0020)` Patient ID, and burned-in screen annotations) prior to transmission.
* **No Persistent Raw Echo Caching:** Volatile DMA ring buffers in GPU memory are overwritten continuously per Coherent Processing Interval (CPI) and zeroed upon study closure.

## 2. Cross-Border Data Residency & OEM Collaboration Boundaries
Because hardware fabrication and clinical engineering span domestic (United States) and international (Philips Healthcare global R&D/manufacturing) facilities, strict data partitioning is enforced:

* **United States Clinical Residency:** All live clinical imaging, hospital network configurations (`clinical_site_config.json`), and patient studies generated at UW Medicine reside exclusively on United States territory.
* **Permitted Cross-Border Engineering Artifacts:** Only non-PHI, synthetic, or tissue-mimicking phantom calibration metrics, parametric OpenSCAD mechanical enclosures (`philips_rt_ultrasound.scad`), and KiCad PCB fabrication files (`philips_rt_ultrasound.net`) may be shared across international borders with authorized OEM manufacturing engineers.
* **Encryption in Transit & at Rest:** All PACS DICOM C-STORE transfers use TLS 1.3 with mutual certificate authentication. Local workstation storage complies with AES-256 full-disk encryption standards.

## 3. Audit & Governance Controls
* **Hardware Abstraction Layer (HAL) Logging:** `rt_us_hardware_hal.py` logs only anonymized hardware telemetry (piezo channel impedance, probe lens temperature, Mechanical Index, and Thermal Index) without recording patient or operator identities.
* **Incident Escalation:** Any suspected unauthorized export of clinical DICOM datasets or non-anonymized acoustic buffers must be reported immediately to Revolutionary Technology Company Security and UW Medicine Compliance.
