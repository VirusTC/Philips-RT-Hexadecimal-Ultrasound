# Export Control & Dual-Use Technology Compliance Notice

**Repository:** `Philips-RT-Hexadecimal-Ultrasound`  
**Organization:** Revolutionary Technology Company (RT)  
**Jurisdiction:** United States Export Administration Regulations (EAR — 15 CFR Parts 730–774)  

---

## 1. Classification & Separation from Defense/Aviation Systems
While the underlying **16-state (0.0V–1.0V, 0.0625V step) hexadecimal analog logic** and **CUDA phased-array beamforming** share foundational wave-physics principles with Revolutionary Technology Company's air traffic control and radar platforms, **this repository is strictly scoped to civil diagnostic medical ultrasound (2–24 MHz acoustic frequencies in soft tissue)**.

* **ITAR Exclusion (22 CFR Parts 120–130):** All radar-specific RF link budgets, GaN X-Band/C-Band T/R modules, FAA obstruction logic, and defense/aerospace telemetry code (`Hexadecimal-AESA-Radar`) are strictly excluded from this repository and maintained in access-controlled private repositories.
* **Medical Device Scope (EAR99 / ECCN 3A991 / 5D992):** Diagnostic medical ultrasound imaging hardware, acoustic transducers, and standard CUDA medical image reconstruction software are generally classified under **EAR99** or anti-terrorism (AT) controlled commercial categories when designed specifically for civil clinical medicine.

## 2. Controlled Sub-Components & Compute Hardware
Contributors, OEM partners (Philips Healthcare), and clinical integrators (UW Medicine) must observe U.S. export regulations governing high-performance computing hardware integrated into the cart:

* **Embedded NVIDIA GPU Modules (ECCN 3A090 / 4A090):** High-throughput datacenter or workstation GPUs (e.g., NVIDIA RTX 6000 Ada or high-TOPS Jetson modules) integrated into the cart compute bay are subject to U.S. Department of Commerce Bureau of Industry and Security (BIS) export and re-export restrictions to embargoed destinations or restricted end-users (Country Groups D:1, D:4, D:5, and E).
* **Custom Analog-to-Hexadecimal ASICs/Comparators:** High-speed multi-channel comparator front-ends exceeding commercial medical sampling thresholds must be reviewed under **ECCN 3A001.a.5** (Analog-to-Digital Converters) prior to international shipment of physical prototypes.

## 3. Prohibited End-Uses & Sanctioned Destinations
In accordance with U.S. law, software, schematics, KiCad netlists, and hardware prototypes derived from this repository **may not** be exported, re-exported, or transferred (in-country):

1. To any country or region subject to comprehensive U.S. trade embargoes (including Cuba, Iran, North Korea, Syria, and the Crimea, Donetsk, or Luhansk regions of Ukraine), or to restricted entities in Russia or Belarus.
2. To any individual or organization listed on the **U.S. BIS Denied Persons List, Entity List, or Unverified List**, or the **OFAC Specially Designated Nationals (SDN) List**.
3. For any prohibited military, missile, nuclear, or chemical/biological weapons end-use under **15 CFR Part 744**.

## 4. OEM & Cross-Border Transfer Protocol
Before transferring physical hardware prototypes, custom comparator silicon, or NVIDIA-equipped compute sleds to international Philips manufacturing or testing facilities, engineers must verify the applicable Export Control Classification Number (ECCN) and record license exceptions (e.g., **ENC** or **TSR**, where eligible) with Revolutionary Technology Company Legal & Trade Compliance.
