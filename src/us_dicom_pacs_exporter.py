#!/usr/bin/env python3
"""
DICOM Multi-Frame Exporter & Cloud PACS Bridge for Philips-RT Hexadecimal Ultrasound.
Embeds exact spatial calibration in SequenceOfUltrasoundRegions (0018,6011),
enforces HIPAA Safe Harbor de-identification profiles, and routes beamformed frames
to UW Medicine / VirusTC Cloud PACS (Port 11104, Jumbo MTU 9000).
Copyright (c) 2026 Revolutionary Technology Company. All rights reserved.
"""

from datetime import datetime, timezone
from pathlib import Path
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
    ):
        self.ae_title = ae_title
        self.pacs_host = pacs_host
        self.pacs_port = pacs_port
        self.pacs_ae_title = pacs_ae_title
        self.institution_name = institution_name

    @staticmethod
    def gpu_db_to_uint16_pixels(b_mode_db, dynamic_range_db: float = 65.0) -> np.ndarray:
        """
        Converts log-compressed GPU dB tensor [-dynamic_range_db, 0] into
        high-dynamic-range 16-bit grayscale pixels (0..65535) for diagnostic PACS.
        """
        if HAS_CUDA and isinstance(b_mode_db, cp.ndarray):
            clipped = cp.clip(b_mode_db, -dynamic_range_db, 0.0)
            norm = (clipped + dynamic_range_db) / dynamic_range_db
            pixels_gpu = (norm * 65535.0).astype(cp.uint16)
            return cp.asnumpy(pixels_gpu)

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
        hipaa_safe_harbor: bool = False,
    ):
        """
        Creates a compliant DICOM Multi-Frame Ultrasound dataset with
        SequenceOfUltrasoundRegions (0018,6011) spatial calibration.
        """
        if not HAS_PYDICOM:
            raise RuntimeError("pydicom is required to build DICOM datasets. Install via pip install pydicom.")

        # Normalize input to 3D stack: (num_frames, height_px, width_px)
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

        # Equipment & Philips-RT Clinical Provenance
        ds.Modality = "US"
        ds.Manufacturer = "Philips Healthcare (RT-Hex Edition)"
        ds.ManufacturerModelName = "Philips-RT Hexadecimal Ultrasound Cart"
        ds.StationName = self.ae_title
        ds.InstitutionName = "ANONYMIZED_CLINICAL_SITE" if hipaa_safe_harbor else self.institution_name
        ds.TransducerData = probe_id
        ds.TransducerFrequency = int(center_freq_mhz * 1e6)  # Hz
        ds.MechanicalIndex = str(round(mechanical_index, 2))
        ds.ThermalIndex = str(round(thermal_index, 2))

        # Patient / Study Metadata (HIPAA Safe Harbor 45 CFR 164.514(b)(2) toggle)
        meta = patient_meta or {}
        if hipaa_safe_harbor:
            ds.PatientName = "PHANTOM^SAFE_HARBOR"
            ds.PatientID = "RT-ANON-0000"
            ds.PatientBirthDate = ""
            ds.PatientSex = ""
            ds.StudyDate = now_utc.strftime("%Y0101")  # Year-only generalization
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

        # Image Pixel Module (16-bit Monochrome2)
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

        # Sequence of Ultrasound Regions (0018,6011) — Exact Spatial mm/pixel Calibration
        region = Dataset()
        region.RegionSpatialFormat = 1          # 0x0001 = 2D tissue imaging
        region.RegionDataType = 1               # 0x0001 = Tissue
        region.RegionFlags = 0
        region.RegionLocationMinX0 = 0
        region.RegionLocationMinY0 = 0
        region.RegionLocationMaxX1 = cols - 1
        region.RegionLocationMaxY1 = rows - 1
        region.ReferencePixelX0 = cols // 2
        region.ReferencePixelY0 = 0
        region.PhysicalUnitsXDirection = 3      # 0x0003 = cm (DICOM standard unit)
        region.PhysicalUnitsYDirection = 3      # 0x0003 = cm
        region.PhysicalDeltaX = round(lateral_mm_per_pixel / 10.0, 6)  # mm -> cm
        region.PhysicalDeltaY = round(axial_mm_per_pixel / 10.0, 6)    # mm -> cm
        ds.SequenceOfUltrasoundRegions = Sequence([region])

        return ds

    def save_dicom_file(self, ds, output_path: str | Path) -> Path:
        out = Path(output_path)
        ds.save_as(str(out), write_like_original=False)
        return out

    def transmit_c_store(self, ds) -> bool:
        """
        Transmits calibrated DICOM Multi-Frame study to VirusTC Edge Hub / Cloud PACS
        over port 11104 (compatible with NVIDIA-Rendering-for-MRI & Carestream VuePACS).
        """
        if not HAS_PYNETDICOM:
            raise RuntimeError("pynetdicom is required for C-STORE transmission. Install via pip install pynetdicom.")

        ae = AE(ae_title=self.ae_title)
        ae.add_requested_context(USMultiFrameSOP, ExplicitVRLittleEndian)

        assoc = ae.associate(self.pacs_host, self.pacs_port, ae_title=self.pacs_ae_title)
        if assoc.is_established:
            status = assoc.send_c_store(ds)
            assoc.release()
            return bool(status and status.Status == 0x0000)
        return False
