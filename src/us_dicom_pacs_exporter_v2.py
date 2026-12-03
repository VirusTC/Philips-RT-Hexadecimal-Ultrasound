#!/usr/bin/env python3
"""
DICOM Multi-Frame Exporter & Cloud PACS Bridge for Philips-RT Hexadecimal Ultrasound.
Loads network, AE Title, HIPAA Safe Harbor, and mTLS 1.3 settings directly from
clinical_site_config.json for zero-code UW Medicine IT deployment.
Copyright (c) 2026 Revolutionary Technology Company. All rights reserved.
"""

from datetime import datetime, timezone
import json
from pathlib import Path
import ssl
import numpy as np

try:
    import cupy as cp
    HAS_CUDA = True
except ImportError:
    cp = None
    HAS_CUDA = False

try:
    import pydicom
    from pydicom.dataset import Dataset, FileMetaDataset
    from pydicom.sequence import Sequence
    from pydicom.uid import ExplicitVRLittleEndian, UltrasoundMultiFrameImageStorage, generate_uid
    HAS_PYDICOM = True
except ImportError:
    HAS_PYDICOM = False

try:
    from pynetdicom import AE
    from pynetdicom.sop_class import UltrasoundMultiFrameImageStorage as USMultiFrameSOP
    HAS_PYNETDICOM = True
except ImportError:
    HAS_PYNETDICOM = False


class PhilipsRTDicomPacsBridge:
    """Packages CUDA-beamformed ultrasound frames into calibrated DICOM objects for PACS."""

    def __init__(
        self,
        ae_title: str = "PHILIPS_RT_HEX01",
        pacs_host: str = "10.0.10.50",
        pacs_port: int = 11104,
        pacs_ae_title: str = "VIRUSTC_PACS_HUB",
        institution_name: str = "UW Medicine - Seattle",
        hipaa_safe_harbor_default: bool = False,
        local_spool_dir: str = "/var/spool/philips_rt_dicom",
        tls_config: dict | None = None,
    ):
        self.ae_title = ae_title
        self.pacs_host = pacs_host
        self.pacs_port = pacs_port
        self.pacs_ae_title = pacs_ae_title
        self.institution_name = institution_name
        self.hipaa_safe_harbor_default = hipaa_safe_harbor_default
        self.local_spool_dir = Path(local_spool_dir)
        self.tls_config = tls_config or {"use_tls": False}

    @classmethod
    def from_site_config(cls, config_path: str | Path = "clinical_site_config.json") -> "PhilipsRTDicomPacsBridge":
        """Initializes PACS routing directly from UW Medicine IT JSON configuration."""
        cfg = json.loads(Path(config_path).read_text(encoding="utf-8"))
        routing = cfg["pacs_dicom_routing"]
        return cls(
            ae_title=routing["station_ae_title"],
            pacs_host=routing["pacs_host_ip"],
            pacs_port=routing["pacs_port"],
            pacs_ae_title=routing["pacs_ae_title"],
            institution_name=routing["institution_name"],
            hipaa_safe_harbor_default=routing["hipaa_safe_harbor_export"],
            local_spool_dir=routing["local_spool_dir"],
            tls_config=routing["tls_security"],
        )

    @staticmethod
    def gpu_db_to_uint16_pixels(b_mode_db, dynamic_range_db: float = 65.0) -> np.ndarray:
        """Converts log-compressed GPU dB tensor into 16-bit grayscale pixels (0..65535)."""
        if HAS_CUDA and isinstance(b_mode_db, cp.ndarray):
            clipped = cp.clip(b_mode_db, -dynamic_range_db, 0.0)
            norm = (clipped + dynamic_range_db) / dynamic_range_db
            return cp.asnumpy((norm * 65535.0).astype(cp.uint16))

        clipped = np.clip(b_mode_db, -dynamic_range_db, 0.0)
        norm = (clipped + dynamic_range_db) / dynamic_range_db
        return (norm * 65535.0).astype(np.uint16)

    def build_dicom_dataset(
        self,
        cine_frames_db,
        axial_mm_per_pixel: float,
        lateral_mm_per_pixel: float,
        probe_id: str = "RT-PHILIPS-L18-5-HEX",
        center_freq_mhz: float = 12.0,
        mechanical_index: float = 1.15,
        thermal_index: float = 0.85,
        patient_meta: dict | None = None,
        hipaa_safe_harbor: bool | None = None,
    ):
        """Builds a calibrated DICOM Multi-Frame Ultrasound dataset with SequenceOfUltrasoundRegions."""
        if not HAS_PYDICOM:
            raise RuntimeError("pydicom is required. Install via pip install pydicom.")

        use_safe_harbor = self.hipaa_safe_harbor_default if hipaa_safe_harbor is None else hipaa_safe_harbor

        if cine_frames_db.ndim == 2:
            cine_frames_db = cine_frames_db[None, :, :]

        num_frames, rows, cols = cine_frames_db.shape
        pixel_stack = np.stack([self.gpu_db_to_uint16_pixels(f) for f in cine_frames_db], axis=0)

        now_utc = datetime.now(timezone.utc)
        sop_instance_uid = generate_uid()

        file_meta = FileMetaDataset()
        file_meta.MediaStorageSOPClassUID = UltrasoundMultiFrameImageStorage
        file_meta.MediaStorageSOPInstanceUID = sop_instance_uid
        file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
        file_meta.ImplementationClassUID = generate_uid()

        ds = Dataset()
        ds.file_meta = file_meta
        ds.SOPClassUID = UltrasoundMultiFrameImageStorage
        ds.SOPInstanceUID = sop_instance_uid
        ds.StudyInstanceUID = generate_uid()
        ds.SeriesInstanceUID = generate_uid()

        ds.Modality = "US"
        ds.Manufacturer = "Philips Healthcare (RT-Hex Edition)"
        ds.ManufacturerModelName = "Philips-RT Hexadecimal Ultrasound Cart"
        ds.StationName = self.ae_title
        ds.InstitutionName = "ANONYMIZED_CLINICAL_SITE" if use_safe_harbor else self.institution_name
        ds.TransducerData = probe_id
        ds.TransducerFrequency = int(center_freq_mhz * 1e6)
        ds.MechanicalIndex = str(round(mechanical_index, 2))
        ds.ThermalIndex = str(round(thermal_index, 2))

        meta = patient_meta or {}
        if use_safe_harbor:
            ds.PatientName = "PHANTOM^SAFE_HARBOR"
            ds.PatientID = "RT-ANON-0000"
            ds.PatientBirthDate = ""
            ds.PatientSex = ""
            ds.StudyDate = now_utc.strftime("%Y0101")
            ds.StudyTime = "000000"
            ds.AccessionNumber = "ANON"
        else:
            ds.PatientName = meta.get("patient_name", "DOE^JANE")
            ds.PatientID = meta.get("patient_id", "UW-000000")
            ds.PatientBirthDate = meta.get("birth_date", "")
            ds.PatientSex = meta.get("sex", "O")
            ds.StudyDate = now_utc.strftime("%Y%m%d")
            ds.StudyTime = now_utc.strftime("%H%M%S")
            ds.AccessionNumber = meta.get("accession_number", "UW-ACC-001")

        ds.SamplesPerPixel = 1
        ds.PhotometricInterpretation = "MONOCHROME2"
        ds.NumberOfFrames = str(num_frames)
        ds.Rows = rows
        ds.Columns = cols
        ds.BitsAllocated = 16
        ds.BitsStored = 16
        ds.HighBit = 15
        ds.PixelRepresentation = 0
        ds.PixelData = pixel_stack.tobytes()

        region = Dataset()
        region.RegionSpatialFormat = 1
        region.RegionDataType = 1
        region.RegionFlags = 0
        region.RegionLocationMinX0 = 0
        region.RegionLocationMinY0 = 0
        region.RegionLocationMaxX1 = cols - 1
        region.RegionLocationMaxY1 = rows - 1
        region.ReferencePixelX0 = cols // 2
        region.ReferencePixelY0 = 0
        region.PhysicalUnitsXDirection = 3
        region.PhysicalUnitsYDirection = 3
        region.PhysicalDeltaX = round(lateral_mm_per_pixel / 10.0, 6)
        region.PhysicalDeltaY = round(axial_mm_per_pixel / 10.0, 6)
        ds.SequenceOfUltrasoundRegions = Sequence([region])

        return ds

    def _build_tls_context(self) -> ssl.SSLContext | None:
        if not self.tls_config.get("use_tls", False):
            return None
        ctx = ssl.create_default_context(ssl.Purpose.SERVER_AUTH, cafile=self.tls_config["ca_cert_path"])
        ctx.minimum_version = ssl.TLSVersion.TLSv1_3
        ctx.load_cert_chain(
            certfile=self.tls_config["client_cert_path"],
            keyfile=self.tls_config["client_key_path"],
        )
        return ctx

    def save_dicom_file(self, ds, output_path: str | Path) -> Path:
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        ds.save_as(str(out), write_like_original=False)
        return out

    def transmit_c_store(self, ds) -> bool:
        """Transmits calibrated DICOM Multi-Frame study to PACS using mTLS 1.3 if enabled."""
        if not HAS_PYNETDICOM:
            raise RuntimeError("pynetdicom is required for C-STORE transmission. Install via pip install pynetdicom.")

        ae = AE(ae_title=self.ae_title)
        ae.add_requested_context(USMultiFrameSOP, ExplicitVRLittleEndian)

        tls_ctx = self._build_tls_context()
        tls_args = (tls_ctx, self.pacs_host) if tls_ctx is not None else None

        assoc = ae.associate(
            self.pacs_host,
            self.pacs_port,
            ae_title=self.pacs_ae_title,
            tls_args=tls_args,
        )
        if assoc.is_established:
            status = assoc.send_c_store(ds)
            assoc.release()
            return bool(status and status.Status == 0x0000)
        return False
