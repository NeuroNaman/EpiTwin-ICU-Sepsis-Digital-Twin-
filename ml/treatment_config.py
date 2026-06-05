"""
ml/treatment_config.py
=======================
Single source of truth for all treatment identifiers, display names,
and descriptions used across the Digital Twin system.

ICU Sepsis treatments:
    antibiotics     → Broad-spectrum Antibiotics (Piperacillin-Tazobactam)
    iv_fluids       → IV Fluid Resuscitation (30 ml/kg crystalloid)
    vasopressors    → Vasopressor Therapy (Norepinephrine first-line)
    no_intervention → Observation Only (control arm)

CRITICAL: Order of TREATMENTS is fixed. Changing the order is a breaking
change that requires full model retraining (one-hot encoding will shift).
To add a new treatment, APPEND to the end — never insert in the middle.
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Canonical Treatment List — ORDER IS FIXED
# ---------------------------------------------------------------------------

TREATMENTS: list[str] = [
    "antibiotics",
    "iv_fluids",
    "vasopressors",
    "no_intervention",
]

# ---------------------------------------------------------------------------
# Display Names
# ---------------------------------------------------------------------------

TREATMENT_NAMES: dict[str, str] = {
    "antibiotics":     "Broad-spectrum Antibiotics",
    "iv_fluids":       "IV Fluid Resuscitation",
    "vasopressors":    "Vasopressor Therapy",
    "no_intervention": "Observation Only",
}

# ---------------------------------------------------------------------------
# Clinical Descriptions
# ---------------------------------------------------------------------------

TREATMENT_DESCRIPTIONS: dict[str, str] = {
    "antibiotics": (
        "Broad-spectrum antibiotic therapy (e.g. Piperacillin-Tazobactam). "
        "First-line intervention for confirmed or suspected sepsis. "
        "Most effective when administered within the first hour of sepsis onset. "
        "Efficacy influenced by patient SOFA score and organ function."
    ),
    "iv_fluids": (
        "Intravenous fluid resuscitation (30 ml/kg crystalloid). "
        "Restores circulating volume in septic shock. "
        "Recommended within first 3 hours per Surviving Sepsis Campaign guidelines. "
        "Most effective in early sepsis before vasopressor dependence develops."
    ),
    "vasopressors": (
        "Vasopressor therapy — Norepinephrine first-line. "
        "Indicated when MAP remains below 65 mmHg despite adequate fluid resuscitation. "
        "Requires continuous ICU monitoring and arterial line access. "
        "Higher SOFA scores correlate with increased vasopressor requirements."
    ),
    "no_intervention": (
        "Observation and monitoring only — no active intervention. "
        "Baseline reference for treatment comparison and risk quantification. "
        "Not recommended once sepsis criteria (qSOFA ≥ 2) are met. "
        "Used as control arm in Digital Twin simulation."
    ),
}

# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def validate_treatment(treatment: str) -> None:
    """
    Raise ValueError if treatment is not in TREATMENTS.

    Args:
        treatment: Treatment identifier string to validate.

    Raises:
        ValueError: If treatment is not in TREATMENTS.
    """
    if treatment not in TREATMENTS:
        raise ValueError(
            f"Unknown treatment '{treatment}'. "
            f"Valid options are: {TREATMENTS}"
        )


def get_treatment_info(treatment: str) -> dict:
    """
    Return complete info dict for a single treatment.

    Args:
        treatment: A valid treatment identifier.

    Returns:
        Dict with keys: id, display_name, description.

    Raises:
        ValueError: If treatment is not valid.
    """
    validate_treatment(treatment)
    return {
        "id":           treatment,
        "display_name": TREATMENT_NAMES[treatment],
        "description":  TREATMENT_DESCRIPTIONS[treatment],
    }


def list_all_treatments() -> list[dict]:
    """Return list of info dicts for every treatment, in canonical order."""
    return [get_treatment_info(t) for t in TREATMENTS]


# ---------------------------------------------------------------------------
# Module-level Sanity Check — runs on import
# ---------------------------------------------------------------------------

_missing_names = [t for t in TREATMENTS if t not in TREATMENT_NAMES]
_missing_descs = [t for t in TREATMENTS if t not in TREATMENT_DESCRIPTIONS]

if _missing_names:
    raise RuntimeError(
        f"treatment_config.py is incomplete — "
        f"TREATMENT_NAMES missing entries for: {_missing_names}"
    )
if _missing_descs:
    raise RuntimeError(
        f"treatment_config.py is incomplete — "
        f"TREATMENT_DESCRIPTIONS missing entries for: {_missing_descs}"
    )


if __name__ == "__main__":
    print("=== Treatment Configuration (ICU Sepsis) ===\n")
    for info in list_all_treatments():
        print(f"  [{info['id']}]")
        print(f"    Name:        {info['display_name']}")
        print(f"    Description: {info['description']}")
        print()
    print(f"Total treatments:  {len(TREATMENTS)}")
    print(f"One-hot order:     {TREATMENTS}")
