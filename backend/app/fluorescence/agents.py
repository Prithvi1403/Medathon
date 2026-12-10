"""Documented fluorescence agent profiles and scientific integrity caveats."""

from typing import Any, Dict

AGENT_PROFILES: Dict[str, Dict[str, Any]] = {
    "5-ALA": {
        "id": "5-ALA",
        "name": "5-ALA / Protoporphyrin IX (PpIX)",
        "short_name": "5-ALA / PpIX",
        "primary": True,
        "purpose": "Visualisation of tumour-associated fluorescence, particularly in high-grade glioma surgery.",
        "scientific_background": (
            "5-aminolevulinic acid (5-ALA) is a metabolic precursor that leads to intracellular accumulation "
            "of fluorescent protoporphyrin IX (PpIX) in certain tumour-associated cells."
        ),
        "expected_appearance": "Pink/red fluorescence emission under blue-violet excitation illumination.",
        "clinical_caveat": (
            "Absence of fluorescence does NOT prove absence of tumour cells. "
            "Do not label non-fluorescent regions as confirmed healthy tissue."
        ),
    },
    "FLUORESCEIN": {
        "id": "FLUORESCEIN",
        "name": "Sodium Fluorescein (FNa)",
        "short_name": "Sodium Fluorescein",
        "primary": False,
        "purpose": "Visualisation of regions associated with blood-brain barrier (BBB) disruption.",
        "scientific_background": (
            "Intravascular fluorophore that accumulates in extracellular tissue spaces where the "
            "blood-brain barrier is disrupted."
        ),
        "expected_appearance": "Green/yellow fluorescence under dedicated excitation and emission filtering.",
        "clinical_caveat": (
            "Sodium fluorescein is NOT a tumour-cell-specific molecular marker. "
            "It can accumulate in non-tumour areas with BBB disruption or surgical trauma."
        ),
    },
    "ICG": {
        "id": "ICG",
        "name": "Indocyanine Green (ICG)",
        "short_name": "ICG (NIR)",
        "primary": False,
        "purpose": "Near-infrared (NIR) vascular and cerebral perfusion imaging.",
        "scientific_background": (
            "Plasma-protein-bound near-infrared fluorophore used to assess vascular patency and "
            "perfusion dynamics over time."
        ),
        "expected_appearance": "Near-infrared fluorescence vascular channel (intensity/time sequence).",
        "clinical_caveat": (
            "Standard ICG vascular fluorescence reflects blood flow/perfusion and is NOT proof "
            "of tumour-cell detection."
        ),
    },
}
