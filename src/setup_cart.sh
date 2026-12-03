#!/usr/bin/env bash
# Pre-Flight Provisioning & Hardware Verification for Philips-RT Hexadecimal Ultrasound Cart
# Target OS: Ubuntu Server 22.04 / 24.04 LTS on Embedded NVIDIA RTX 6000 Ada / Jetson AGX Sled
# Copyright (c) 2026 Revolutionary Technology Company. All rights reserved.

set -euo pipefail

INSTALL_DIR="/opt/philips-rt-ultrasound"
SPOOL_DIR="/var/spool/philips_rt_dicom"
CERT_DIR="/etc/ssl/uw_medicine"
SERVICE_NAME="philips-rt-ultrasound.service"
NIC_IFACE="${1:-eth0}"

echo "=================================================================="
echo " Philips-RT Hexadecimal Ultrasound Cart — Edge Compute Setup"
echo "=================================================================="

if [[ $EUID -ne 0 ]]; then
   echo "[ERROR] Run this script as root: sudo ./setup_cart.sh [network_interface]"
   exit 1
fi

# 1. Verify NVIDIA GPU & Driver Presence
echo "[1/6] Checking embedded NVIDIA GPU & CUDA driver..."
if command -v nvidia-smi &> /dev/null; then
    nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader
    # Lock persistence mode so GPU never sleeps between patient scans
    nvidia-smi -pm 1 || true
else
    echo "[WARN] nvidia-smi not found. System will fall back to CPU NumPy mode until NVIDIA drivers (>=535) are installed."
fi

# 2. Configure 9000 MTU Jumbo Frames for Hospital DICOM VLAN (IT-Network-DICOM-QoS)
echo "[2/6] Configuring 9000-byte Jumbo Frames on ${NIC_IFACE}..."
if ip link show "${NIC_IFACE}" &> /dev/null; then
    ip link set dev "${NIC_IFACE}" mtu 9000 || echo "[WARN] Could not set MTU 9000 on ${NIC_IFACE}; verify switch port trunk."
else
    echo "[WARN] Network interface ${NIC_IFACE} not found; skipping MTU configuration."
fi

# 3. Create Clinical Runtime Directories & Locked Spool Permissions
echo "[3/6] Creating runtime, DICOM spool, and mTLS certificate directories..."
mkdir -p "${INSTALL_DIR}" "${SPOOL_DIR}" "${CERT_DIR}"
chmod 750 "${SPOOL_DIR}" "${CERT_DIR}"

# Copy repository files into /opt/philips-rt-ultrasound
cp -r ./* "${INSTALL_DIR}/"

# 4. Provision Isolated Python Virtual Environment & Dependencies
echo "[4/6] Installing Python dependencies into ${INSTALL_DIR}/venv..."
apt-get update -qq
apt-get install -y -qq python3-venv python3-pip dcmtk jq
python3 -m venv "${INSTALL_DIR}/venv"
"${INSTALL_DIR}/venv/bin/pip" install --upgrade pip -q
"${INSTALL_DIR}/venv/bin/pip" install -r "${INSTALL_DIR}/requirements.txt" -q

# 5. Run Unified Schema Validation & Pre-Flight Acoustic/Safety Self-Test
echo "[5/6] Validating clinical_site_config.json & running pre-flight safety audit..."
cd "${INSTALL_DIR}"
"${INSTALL_DIR}/venv/bin/python" compile_ultrasound_build.py \
    --config clinical_site_config.json \
    --schema clinical_site_config.schema.json

"${INSTALL_DIR}/venv/bin/python" main_cart_runtime.py \
    --config clinical_site_config.json \
    --frames 4

# 6. Install & Enable Self-Healing Systemd Service
echo "[6/6] Installing ${SERVICE_NAME}..."
cp "${INSTALL_DIR}/${SERVICE_NAME}" "/etc/systemd/system/${SERVICE_NAME}"
systemctl daemon-reload
systemctl enable "${SERVICE_NAME}"
systemctl restart "${SERVICE_NAME}"

echo "=================================================================="
echo " [OK] Philips-RT Hexadecimal Ultrasound Edge Sled Ready!"
echo " Monitor live telemetry: journalctl -u ${SERVICE_NAME} -f"
echo "=================================================================="
