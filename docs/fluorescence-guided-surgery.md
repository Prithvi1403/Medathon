# Fluorescence-Guided Surgery (FGS) & Margin Analysis — Architecture & Limitations

## Overview
The **Fluorescence Imaging** module (`/fluorescence`) provides a dedicated optical workstation for **5-ALA / PpIX**, **Sodium Fluorescein (FNa)**, and **Indocyanine Green (ICG)** within TumorTwin 4D.

## Implemented Architecture
- **Agents (`backend/app/fluorescence/agents.py`)**: Separate optical profiles with biological mechanism and non-diagnostic caveats (no dosing recommendations).
- **Camera Adapters (`backend/app/fluorescence/adapters.py`)**:
  - `FluorescenceCameraAdapter` interface
  - `UploadedImageAdapter` & `RecordedVideoAdapter` (`hardware_connected=False`)
  - `MicroscopeExoscopeCameraAdapter` stub (raises `NotImplementedError` until physical OR microscope/exoscope hardware is integrated)
- **Analysis & Review (`backend/app/fluorescence/service.py`, `backend/app/api/routers/fluorescence.py`)**:
  - Pixel-sampled Signal ROI & Background ROI statistics; Signal-to-Background Ratio (SBR) computed only when both ROIs are drawn.
  - Experimental intensity-contour overlay (`experimental_intensity_visualization`, `calibrated_confidence_available=False`).
  - Human review (`accepted`, `rejected`, `uncertain`) persisted to `data/fluorescence/reviews.json`.
- **3D Brain Twin Registration Guard**:
  - `/api/fluorescence/cases` enforces `registration_status = "unavailable_2d_optical_only"` and `twin_3d_update_permitted = False` because 2D optical frames lack calibrated camera-to-patient spatial transforms.

## Known Limitations
1. **No Public Large-Scale Paired 5-ALA/Fluorescein/ICG Benchmark Dataset**: Due to HIPAA/GDPR privacy and proprietary surgical microscope formats (Zeiss BLUE 400 / Leica FL400), no large unrestricted paired white-light + fluorescence video dataset is bundled; users upload their own genuine surgical images or MP4/WebM recordings.
2. **No Trained FGS Cancer Segmentation Model**: The intensity-contour filter is an experimental visual aid, not a trained classifier or histopathological margin confirmation.
3. **No Live OR Hardware Connection**: Recorded video playback and uploaded images are clearly separated from live surgical camera feeds.
4. **No Millimetre Physical Margin Calibration**: Uncalibrated 2D optical frames cannot yield physical mm measurements or 3D Brain Twin projection.
