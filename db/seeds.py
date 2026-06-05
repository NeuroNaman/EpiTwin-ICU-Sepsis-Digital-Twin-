"""
db/seeds.py
============
Preset ICU sepsis patient seed data for the Digital Twin database.

10 patients covering the full sepsis severity spectrum:
    SOFA proxy 0.18–0.90 (low → critical)
    Ages 32–72
    Conditions: pneumonia, UTI, abdominal, soft-tissue, renal failure,
                CRBSI, post-surgical, respiratory failure, MDR organism,
                postpartum sepsis

Vitals are in ICU-scaled ranges matching physionet_converter SCALE_CONFIG
output bounds (after PhysioNet → Digital Twin scaling).

SOFA severity proxy drives treatment personalisation:
    Low  (0.0–0.3) → preserved organ function
    Mid  (0.3–0.6) → partial dysfunction
    High (0.6–1.0) → multi-organ dysfunction
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Preset ICU Sepsis Patients
# ---------------------------------------------------------------------------

PRESET_PATIENTS: list[dict] = [
    {
        "patient_id": 1, "name": "Arjun Sharma", "age": 58, "gender": "M",
        "med_condition": "Septic Shock — Pneumonia Source",
        "weight": 78.0, "height": 172.0,
        "genetic_risk": 0.72,
        "vitals": [
            {"timestep": 0,  "blood_pressure": 88.0,  "glucose": 168.0, "heart_rate": 118.0, "inflammation": 3.6},
            {"timestep": 1,  "blood_pressure": 85.0,  "glucose": 172.0, "heart_rate": 122.0, "inflammation": 3.8},
            {"timestep": 2,  "blood_pressure": 82.0,  "glucose": 180.0, "heart_rate": 125.0, "inflammation": 3.9},
            {"timestep": 3,  "blood_pressure": 79.0,  "glucose": 185.0, "heart_rate": 128.0, "inflammation": 3.7},
            {"timestep": 4,  "blood_pressure": 84.0,  "glucose": 178.0, "heart_rate": 120.0, "inflammation": 3.5},
            {"timestep": 5,  "blood_pressure": 90.0,  "glucose": 165.0, "heart_rate": 115.0, "inflammation": 3.2},
            {"timestep": 6,  "blood_pressure": 95.0,  "glucose": 158.0, "heart_rate": 110.0, "inflammation": 2.9},
            {"timestep": 7,  "blood_pressure": 98.0,  "glucose": 152.0, "heart_rate": 106.0, "inflammation": 2.7},
            {"timestep": 8,  "blood_pressure": 102.0, "glucose": 145.0, "heart_rate": 102.0, "inflammation": 2.4},
            {"timestep": 9,  "blood_pressure": 105.0, "glucose": 140.0, "heart_rate": 98.0,  "inflammation": 2.1},
            {"timestep": 10, "blood_pressure": 108.0, "glucose": 135.0, "heart_rate": 95.0,  "inflammation": 1.9},
            {"timestep": 11, "blood_pressure": 112.0, "glucose": 130.0, "heart_rate": 92.0,  "inflammation": 1.7},
        ],
    },
    {
        "patient_id": 2, "name": "Priya Patel", "age": 45, "gender": "F",
        "med_condition": "Sepsis — Urinary Tract Source",
        "weight": 62.0, "height": 158.0,
        "genetic_risk": 0.28,
        "vitals": [
            {"timestep": 0,  "blood_pressure": 105.0, "glucose": 145.0, "heart_rate": 102.0, "inflammation": 2.2},
            {"timestep": 1,  "blood_pressure": 108.0, "glucose": 140.0, "heart_rate": 98.0,  "inflammation": 2.0},
            {"timestep": 2,  "blood_pressure": 112.0, "glucose": 135.0, "heart_rate": 95.0,  "inflammation": 1.8},
            {"timestep": 3,  "blood_pressure": 115.0, "glucose": 130.0, "heart_rate": 92.0,  "inflammation": 1.6},
            {"timestep": 4,  "blood_pressure": 118.0, "glucose": 125.0, "heart_rate": 89.0,  "inflammation": 1.4},
            {"timestep": 5,  "blood_pressure": 120.0, "glucose": 120.0, "heart_rate": 86.0,  "inflammation": 1.3},
            {"timestep": 6,  "blood_pressure": 122.0, "glucose": 118.0, "heart_rate": 84.0,  "inflammation": 1.2},
            {"timestep": 7,  "blood_pressure": 124.0, "glucose": 115.0, "heart_rate": 82.0,  "inflammation": 1.1},
            {"timestep": 8,  "blood_pressure": 125.0, "glucose": 112.0, "heart_rate": 80.0,  "inflammation": 1.0},
            {"timestep": 9,  "blood_pressure": 126.0, "glucose": 110.0, "heart_rate": 78.0,  "inflammation": 0.9},
            {"timestep": 10, "blood_pressure": 127.0, "glucose": 108.0, "heart_rate": 76.0,  "inflammation": 0.85},
            {"timestep": 11, "blood_pressure": 128.0, "glucose": 106.0, "heart_rate": 75.0,  "inflammation": 0.8},
        ],
    },
    {
        "patient_id": 3, "name": "Rahul Verma", "age": 67, "gender": "M",
        "med_condition": "Severe Sepsis — Abdominal Source",
        "weight": 85.0, "height": 170.0,
        "genetic_risk": 0.85,
        "vitals": [
            {"timestep": 0,  "blood_pressure": 75.0,  "glucose": 210.0, "heart_rate": 135.0, "inflammation": 3.8},
            {"timestep": 1,  "blood_pressure": 72.0,  "glucose": 220.0, "heart_rate": 138.0, "inflammation": 3.9},
            {"timestep": 2,  "blood_pressure": 70.0,  "glucose": 228.0, "heart_rate": 140.0, "inflammation": 3.8},
            {"timestep": 3,  "blood_pressure": 74.0,  "glucose": 218.0, "heart_rate": 136.0, "inflammation": 3.7},
            {"timestep": 4,  "blood_pressure": 78.0,  "glucose": 208.0, "heart_rate": 130.0, "inflammation": 3.5},
            {"timestep": 5,  "blood_pressure": 82.0,  "glucose": 198.0, "heart_rate": 125.0, "inflammation": 3.3},
            {"timestep": 6,  "blood_pressure": 86.0,  "glucose": 188.0, "heart_rate": 120.0, "inflammation": 3.1},
            {"timestep": 7,  "blood_pressure": 90.0,  "glucose": 178.0, "heart_rate": 115.0, "inflammation": 2.9},
            {"timestep": 8,  "blood_pressure": 94.0,  "glucose": 168.0, "heart_rate": 110.0, "inflammation": 2.6},
            {"timestep": 9,  "blood_pressure": 98.0,  "glucose": 158.0, "heart_rate": 105.0, "inflammation": 2.3},
            {"timestep": 10, "blood_pressure": 102.0, "glucose": 150.0, "heart_rate": 100.0, "inflammation": 2.0},
            {"timestep": 11, "blood_pressure": 106.0, "glucose": 142.0, "heart_rate": 96.0,  "inflammation": 1.8},
        ],
    },
    {
        "patient_id": 4, "name": "Sneha Iyer", "age": 32, "gender": "F",
        "med_condition": "Early Sepsis — Soft Tissue Source",
        "weight": 58.0, "height": 162.0,
        "genetic_risk": 0.18,
        "vitals": [
            {"timestep": 0,  "blood_pressure": 110.0, "glucose": 138.0, "heart_rate": 104.0, "inflammation": 1.9},
            {"timestep": 1,  "blood_pressure": 112.0, "glucose": 134.0, "heart_rate": 100.0, "inflammation": 1.7},
            {"timestep": 2,  "blood_pressure": 115.0, "glucose": 130.0, "heart_rate": 97.0,  "inflammation": 1.6},
            {"timestep": 3,  "blood_pressure": 118.0, "glucose": 126.0, "heart_rate": 94.0,  "inflammation": 1.4},
            {"timestep": 4,  "blood_pressure": 120.0, "glucose": 122.0, "heart_rate": 91.0,  "inflammation": 1.3},
            {"timestep": 5,  "blood_pressure": 122.0, "glucose": 118.0, "heart_rate": 88.0,  "inflammation": 1.2},
            {"timestep": 6,  "blood_pressure": 124.0, "glucose": 115.0, "heart_rate": 85.0,  "inflammation": 1.1},
            {"timestep": 7,  "blood_pressure": 126.0, "glucose": 112.0, "heart_rate": 83.0,  "inflammation": 1.0},
            {"timestep": 8,  "blood_pressure": 127.0, "glucose": 110.0, "heart_rate": 81.0,  "inflammation": 0.95},
            {"timestep": 9,  "blood_pressure": 128.0, "glucose": 108.0, "heart_rate": 79.0,  "inflammation": 0.9},
            {"timestep": 10, "blood_pressure": 129.0, "glucose": 106.0, "heart_rate": 78.0,  "inflammation": 0.85},
            {"timestep": 11, "blood_pressure": 130.0, "glucose": 104.0, "heart_rate": 76.0,  "inflammation": 0.8},
        ],
    },
    {
        "patient_id": 5, "name": "Vikram Singh", "age": 72, "gender": "M",
        "med_condition": "Sepsis with Renal Failure",
        "weight": 70.0, "height": 168.0,
        "genetic_risk": 0.78,
        "vitals": [
            {"timestep": 0,  "blood_pressure": 92.0,  "glucose": 195.0, "heart_rate": 115.0, "inflammation": 3.4},
            {"timestep": 1,  "blood_pressure": 90.0,  "glucose": 200.0, "heart_rate": 118.0, "inflammation": 3.5},
            {"timestep": 2,  "blood_pressure": 88.0,  "glucose": 205.0, "heart_rate": 120.0, "inflammation": 3.6},
            {"timestep": 3,  "blood_pressure": 86.0,  "glucose": 210.0, "heart_rate": 122.0, "inflammation": 3.5},
            {"timestep": 4,  "blood_pressure": 90.0,  "glucose": 202.0, "heart_rate": 118.0, "inflammation": 3.3},
            {"timestep": 5,  "blood_pressure": 94.0,  "glucose": 194.0, "heart_rate": 114.0, "inflammation": 3.1},
            {"timestep": 6,  "blood_pressure": 98.0,  "glucose": 186.0, "heart_rate": 110.0, "inflammation": 2.9},
            {"timestep": 7,  "blood_pressure": 102.0, "glucose": 178.0, "heart_rate": 106.0, "inflammation": 2.7},
            {"timestep": 8,  "blood_pressure": 105.0, "glucose": 170.0, "heart_rate": 102.0, "inflammation": 2.5},
            {"timestep": 9,  "blood_pressure": 108.0, "glucose": 162.0, "heart_rate": 98.0,  "inflammation": 2.3},
            {"timestep": 10, "blood_pressure": 110.0, "glucose": 155.0, "heart_rate": 95.0,  "inflammation": 2.1},
            {"timestep": 11, "blood_pressure": 112.0, "glucose": 148.0, "heart_rate": 92.0,  "inflammation": 1.9},
        ],
    },
    {
        "patient_id": 6, "name": "Anjali Reddy", "age": 54, "gender": "F",
        "med_condition": "Sepsis — Catheter-Related Bloodstream Infection",
        "weight": 65.0, "height": 160.0,
        "genetic_risk": 0.42,
        "vitals": [
            {"timestep": 0,  "blood_pressure": 100.0, "glucose": 160.0, "heart_rate": 108.0, "inflammation": 2.6},
            {"timestep": 1,  "blood_pressure": 98.0,  "glucose": 165.0, "heart_rate": 110.0, "inflammation": 2.7},
            {"timestep": 2,  "blood_pressure": 102.0, "glucose": 158.0, "heart_rate": 106.0, "inflammation": 2.5},
            {"timestep": 3,  "blood_pressure": 106.0, "glucose": 152.0, "heart_rate": 102.0, "inflammation": 2.3},
            {"timestep": 4,  "blood_pressure": 110.0, "glucose": 146.0, "heart_rate": 98.0,  "inflammation": 2.1},
            {"timestep": 5,  "blood_pressure": 113.0, "glucose": 140.0, "heart_rate": 95.0,  "inflammation": 1.9},
            {"timestep": 6,  "blood_pressure": 116.0, "glucose": 135.0, "heart_rate": 92.0,  "inflammation": 1.7},
            {"timestep": 7,  "blood_pressure": 118.0, "glucose": 130.0, "heart_rate": 89.0,  "inflammation": 1.6},
            {"timestep": 8,  "blood_pressure": 120.0, "glucose": 126.0, "heart_rate": 87.0,  "inflammation": 1.4},
            {"timestep": 9,  "blood_pressure": 122.0, "glucose": 122.0, "heart_rate": 85.0,  "inflammation": 1.3},
            {"timestep": 10, "blood_pressure": 124.0, "glucose": 118.0, "heart_rate": 83.0,  "inflammation": 1.2},
            {"timestep": 11, "blood_pressure": 125.0, "glucose": 115.0, "heart_rate": 81.0,  "inflammation": 1.1},
        ],
    },
    {
        "patient_id": 7, "name": "Deepak Gupta", "age": 61, "gender": "M",
        "med_condition": "Septic Shock — Post-Surgical",
        "weight": 88.0, "height": 174.0,
        "genetic_risk": 0.68,
        "vitals": [
            {"timestep": 0,  "blood_pressure": 80.0,  "glucose": 185.0, "heart_rate": 128.0, "inflammation": 3.5},
            {"timestep": 1,  "blood_pressure": 78.0,  "glucose": 192.0, "heart_rate": 132.0, "inflammation": 3.6},
            {"timestep": 2,  "blood_pressure": 82.0,  "glucose": 188.0, "heart_rate": 128.0, "inflammation": 3.4},
            {"timestep": 3,  "blood_pressure": 86.0,  "glucose": 180.0, "heart_rate": 124.0, "inflammation": 3.2},
            {"timestep": 4,  "blood_pressure": 90.0,  "glucose": 172.0, "heart_rate": 120.0, "inflammation": 3.0},
            {"timestep": 5,  "blood_pressure": 94.0,  "glucose": 164.0, "heart_rate": 116.0, "inflammation": 2.8},
            {"timestep": 6,  "blood_pressure": 98.0,  "glucose": 156.0, "heart_rate": 112.0, "inflammation": 2.6},
            {"timestep": 7,  "blood_pressure": 102.0, "glucose": 148.0, "heart_rate": 108.0, "inflammation": 2.4},
            {"timestep": 8,  "blood_pressure": 106.0, "glucose": 140.0, "heart_rate": 104.0, "inflammation": 2.2},
            {"timestep": 9,  "blood_pressure": 109.0, "glucose": 133.0, "heart_rate": 100.0, "inflammation": 2.0},
            {"timestep": 10, "blood_pressure": 112.0, "glucose": 126.0, "heart_rate": 96.0,  "inflammation": 1.8},
            {"timestep": 11, "blood_pressure": 115.0, "glucose": 120.0, "heart_rate": 92.0,  "inflammation": 1.6},
        ],
    },
    {
        "patient_id": 8, "name": "Meera Nair", "age": 49, "gender": "F",
        "med_condition": "Sepsis — Pneumonia with Respiratory Failure",
        "weight": 60.0, "height": 155.0,
        "genetic_risk": 0.55,
        "vitals": [
            {"timestep": 0,  "blood_pressure": 96.0,  "glucose": 172.0, "heart_rate": 112.0, "inflammation": 3.0},
            {"timestep": 1,  "blood_pressure": 94.0,  "glucose": 178.0, "heart_rate": 115.0, "inflammation": 3.1},
            {"timestep": 2,  "blood_pressure": 98.0,  "glucose": 170.0, "heart_rate": 112.0, "inflammation": 2.9},
            {"timestep": 3,  "blood_pressure": 102.0, "glucose": 162.0, "heart_rate": 108.0, "inflammation": 2.7},
            {"timestep": 4,  "blood_pressure": 106.0, "glucose": 154.0, "heart_rate": 104.0, "inflammation": 2.5},
            {"timestep": 5,  "blood_pressure": 110.0, "glucose": 146.0, "heart_rate": 100.0, "inflammation": 2.3},
            {"timestep": 6,  "blood_pressure": 113.0, "glucose": 140.0, "heart_rate": 97.0,  "inflammation": 2.1},
            {"timestep": 7,  "blood_pressure": 116.0, "glucose": 134.0, "heart_rate": 94.0,  "inflammation": 1.9},
            {"timestep": 8,  "blood_pressure": 118.0, "glucose": 128.0, "heart_rate": 91.0,  "inflammation": 1.7},
            {"timestep": 9,  "blood_pressure": 120.0, "glucose": 124.0, "heart_rate": 88.0,  "inflammation": 1.6},
            {"timestep": 10, "blood_pressure": 122.0, "glucose": 120.0, "heart_rate": 86.0,  "inflammation": 1.5},
            {"timestep": 11, "blood_pressure": 124.0, "glucose": 116.0, "heart_rate": 84.0,  "inflammation": 1.4},
        ],
    },
    {
        "patient_id": 9, "name": "Sanjay Kumar", "age": 63, "gender": "M",
        "med_condition": "Severe Sepsis — Multi-Drug Resistant Organism",
        "weight": 82.0, "height": 175.0,
        "genetic_risk": 0.90,
        "vitals": [
            {"timestep": 0,  "blood_pressure": 70.0,  "glucose": 240.0, "heart_rate": 142.0, "inflammation": 3.9},
            {"timestep": 1,  "blood_pressure": 68.0,  "glucose": 248.0, "heart_rate": 145.0, "inflammation": 3.9},
            {"timestep": 2,  "blood_pressure": 72.0,  "glucose": 238.0, "heart_rate": 140.0, "inflammation": 3.8},
            {"timestep": 3,  "blood_pressure": 76.0,  "glucose": 228.0, "heart_rate": 136.0, "inflammation": 3.7},
            {"timestep": 4,  "blood_pressure": 80.0,  "glucose": 218.0, "heart_rate": 132.0, "inflammation": 3.6},
            {"timestep": 5,  "blood_pressure": 84.0,  "glucose": 208.0, "heart_rate": 128.0, "inflammation": 3.5},
            {"timestep": 6,  "blood_pressure": 88.0,  "glucose": 198.0, "heart_rate": 124.0, "inflammation": 3.3},
            {"timestep": 7,  "blood_pressure": 92.0,  "glucose": 188.0, "heart_rate": 120.0, "inflammation": 3.1},
            {"timestep": 8,  "blood_pressure": 96.0,  "glucose": 178.0, "heart_rate": 116.0, "inflammation": 2.9},
            {"timestep": 9,  "blood_pressure": 100.0, "glucose": 168.0, "heart_rate": 112.0, "inflammation": 2.7},
            {"timestep": 10, "blood_pressure": 104.0, "glucose": 158.0, "heart_rate": 108.0, "inflammation": 2.5},
            {"timestep": 11, "blood_pressure": 108.0, "glucose": 150.0, "heart_rate": 104.0, "inflammation": 2.3},
        ],
    },
    {
        "patient_id": 10, "name": "Kavya Menon", "age": 38, "gender": "F",
        "med_condition": "Sepsis — Postpartum Infection",
        "weight": 62.0, "height": 160.0,
        "genetic_risk": 0.22,
        "vitals": [
            {"timestep": 0,  "blood_pressure": 108.0, "glucose": 142.0, "heart_rate": 106.0, "inflammation": 2.1},
            {"timestep": 1,  "blood_pressure": 110.0, "glucose": 138.0, "heart_rate": 102.0, "inflammation": 1.9},
            {"timestep": 2,  "blood_pressure": 113.0, "glucose": 134.0, "heart_rate": 99.0,  "inflammation": 1.7},
            {"timestep": 3,  "blood_pressure": 116.0, "glucose": 130.0, "heart_rate": 96.0,  "inflammation": 1.6},
            {"timestep": 4,  "blood_pressure": 118.0, "glucose": 126.0, "heart_rate": 93.0,  "inflammation": 1.4},
            {"timestep": 5,  "blood_pressure": 120.0, "glucose": 122.0, "heart_rate": 90.0,  "inflammation": 1.3},
            {"timestep": 6,  "blood_pressure": 122.0, "glucose": 119.0, "heart_rate": 88.0,  "inflammation": 1.2},
            {"timestep": 7,  "blood_pressure": 124.0, "glucose": 116.0, "heart_rate": 86.0,  "inflammation": 1.1},
            {"timestep": 8,  "blood_pressure": 125.0, "glucose": 113.0, "heart_rate": 84.0,  "inflammation": 1.0},
            {"timestep": 9,  "blood_pressure": 126.0, "glucose": 110.0, "heart_rate": 82.0,  "inflammation": 0.95},
            {"timestep": 10, "blood_pressure": 127.0, "glucose": 108.0, "heart_rate": 80.0,  "inflammation": 0.9},
            {"timestep": 11, "blood_pressure": 128.0, "glucose": 106.0, "heart_rate": 78.0,  "inflammation": 0.85},
        ],
    },
]


# ---------------------------------------------------------------------------
# Seed Runner
# ---------------------------------------------------------------------------

def run_seeds(db) -> None:
    """
    Seed the database with preset ICU sepsis patients on first run.
    Safe to call on every startup — skips if data already exists.
    """
    from db.database import PatientProfile, VitalHistory

    if db.query(PatientProfile).count() > 0:
        logger.debug("Seed data already present — skipping.")
        return

    logger.info("Seeding %d preset ICU sepsis patients...", len(PRESET_PATIENTS))

    for p in PRESET_PATIENTS:
        profile = PatientProfile(
            patient_id=p["patient_id"],
            name=p["name"],
            age=p["age"],
            gender=p["gender"],
            med_condition=p["med_condition"],
            weight=p["weight"],
            height=p["height"],
            genetic_risk=p["genetic_risk"],
        )
        db.add(profile)

        for v in p["vitals"]:
            vital = VitalHistory(
                patient_id=p["patient_id"],
                timestep=v["timestep"],
                blood_pressure=v["blood_pressure"],
                glucose=v["glucose"],
                heart_rate=v["heart_rate"],
                inflammation=v["inflammation"],
            )
            db.add(vital)

    db.commit()
    logger.info("Seeded %d ICU sepsis patients successfully.", len(PRESET_PATIENTS))
