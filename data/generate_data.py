"""
Generate a SYNTHETIC dataset for a mid-sized pathology lab (Oct-Dec 2025).

No real patient, doctor or lab data is used. All names are invented, and the
numbers are random draws with realistic patterns built in:
  * fewer patients on Sundays, a Monday rush and a morning peak
  * a dengue/fever season in October (more CBC, NS1 and platelet tests)
  * longer turnaround times (TAT) for culture and histopathology
  * more TAT breaches on busy mornings and on Sundays (fewer staff)

Run:  python data/generate_data.py
Writes: patients.csv, doctors.csv, tests.csv, orders.csv, order_items.csv
"""
from pathlib import Path
import numpy as np
import pandas as pd

SEED = 42
rng = np.random.default_rng(SEED)
OUT = Path(__file__).resolve().parent
START, END = pd.Timestamp("2025-10-01"), pd.Timestamp("2025-12-31")

# ---------------------------------------------------------------- test master
TESTS = [
    # code, name, department, price (INR), TAT target (hours), base weight
    ("CBC",   "Complete Blood Count",          "Haematology",       300,  4, 30),
    ("ESR",   "Erythrocyte Sedimentation Rate", "Haematology",      120,  4, 10),
    ("PLT",   "Platelet Count",                 "Haematology",       150,  4,  6),
    ("HBA1C", "HbA1c",                          "Biochemistry",      550,  6, 10),
    ("FBS",   "Fasting Blood Sugar",            "Biochemistry",      100,  4, 14),
    ("LFT",   "Liver Function Test",            "Biochemistry",      650,  6, 10),
    ("KFT",   "Kidney Function Test",           "Biochemistry",      600,  6, 10),
    ("LIPID", "Lipid Profile",                  "Biochemistry",      700,  6,  9),
    ("TSH",   "TSH",                            "Immunoassay",       400,  8,  9),
    ("THY3",  "Thyroid Profile (T3 T4 TSH)",    "Immunoassay",       650,  8,  5),
    ("VITD",  "Vitamin D (25-OH)",              "Immunoassay",      1400, 24,  4),
    ("VITB12","Vitamin B12",                    "Immunoassay",      1000, 24,  3),
    ("NS1",   "Dengue NS1 Antigen",             "Serology",          800,  6,  3),
    ("WIDAL", "Widal Test",                     "Serology",          250,  6,  3),
    ("CRP",   "C-Reactive Protein",             "Serology",          500,  6,  4),
    ("URINE", "Urine Routine & Microscopy",     "Clinical Pathology",150,  3,  9),
    ("UCS",   "Urine Culture & Sensitivity",    "Microbiology",      800, 72,  3),
    ("BCS",   "Blood Culture & Sensitivity",    "Microbiology",     1200, 120, 1),
    ("HISTO", "Histopathology (Small Biopsy)",  "Histopathology",   1800, 96,  1),
    ("PAP",   "PAP Smear (Cytology)",           "Histopathology",    900, 72,  1),
]
tests = pd.DataFrame(TESTS, columns=["test_code", "test_name", "department",
                                     "price", "tat_target_hours", "weight"])

# ------------------------------------------------------------- doctor master
FIRST = ["A.", "S.", "R.", "P.", "M.", "V.", "N.", "K.", "D.", "G.", "J.", "H."]
LAST = ["Kulkarni", "Patil", "Joshi", "Deshmukh", "Shinde", "Pawar", "Jadhav",
        "Gaikwad", "Bhosale", "More", "Kale", "Rane", "Wagh", "Salunke",
        "Chavan", "Thorat", "Mane", "Sawant"]
SPECIALTY = ["General Physician", "General Physician", "General Physician",
             "Gynaecologist", "Paediatrician", "Diabetologist", "Surgeon",
             "Orthopaedic", "Cardiologist"]
n_doc = 40
doctors = pd.DataFrame({
    "doctor_id": [f"D{i:03d}" for i in range(1, n_doc + 1)],
    "doctor_name": [f"Dr. {rng.choice(FIRST)} {rng.choice(LAST)}" for _ in range(n_doc)],
    "specialty": rng.choice(SPECIALTY, n_doc),
})
doctors.loc[0, "doctor_name"] = "Self / Walk-in"
doctors.loc[0, "specialty"] = "Walk-in"
# A few doctors refer many patients, most refer a few (long tail)
doc_weight = rng.lognormal(0, 1.0, n_doc)
doc_weight[0] = 0
doc_weight = 0.8 * doc_weight / doc_weight.sum()
doc_weight[0] = 0.2                              # ~20% walk-ins

# ------------------------------------------------------------ patient master
AREAS = ["CIDCO", "Garkheda", "Jalna Road", "Osmanpura", "Cantonment",
         "Waluj", "Padegaon", "Beed Bypass", "Harsul", "Paithan Gate"]
n_pat = 2200
patients = pd.DataFrame({
    "patient_id": [f"P{i:05d}" for i in range(1, n_pat + 1)],
    "gender": rng.choice(["M", "F"], n_pat, p=[0.47, 0.53]),
    "age": np.clip(rng.normal(42, 18, n_pat).round(), 1, 92).astype(int),
    "area": rng.choice(AREAS, n_pat),
})
# some patients are "regulars" (diabetics, thyroid follow-ups)
pat_weight = rng.gamma(0.6, 1.0, n_pat)
pat_weight /= pat_weight.sum()

# ------------------------------------------------------------------ orders
DOW_FACTOR = {0: 1.35, 1: 1.1, 2: 1.05, 3: 1.0, 4: 1.0, 5: 0.95, 6: 0.45}
HOURS = np.arange(7, 21)
HOUR_W = np.array([6, 12, 14, 13, 10, 7, 5, 4, 4, 5, 6, 5, 3, 2], float)
HOUR_W /= HOUR_W.sum()

orders, items = [], []
oid = iid = 0
for day in pd.date_range(START, END, freq="D"):
    fever_season = 1.0 + 0.9 * np.exp(-((day - pd.Timestamp("2025-10-12")).days / 14) ** 2)
    n_orders = rng.poisson(28 * DOW_FACTOR[day.dayofweek] * (1 + 0.15 * (fever_season - 1)))
    for _ in range(n_orders):
        oid += 1
        hour = rng.choice(HOURS, p=HOUR_W)
        ts = day + pd.Timedelta(hours=int(hour), minutes=int(rng.integers(0, 60)))
        pid = rng.choice(patients.patient_id, p=pat_weight)
        did = rng.choice(doctors.doctor_id, p=doc_weight)
        # choose 1-4 tests; fever season boosts CBC/NS1/PLT/WIDAL/CRP
        w = tests.weight.to_numpy(float).copy()
        for code in ("CBC", "NS1", "PLT", "WIDAL", "CRP"):
            w[tests.test_code.eq(code).to_numpy()] *= fever_season ** 2
        w /= w.sum()
        k = int(rng.choice([1, 2, 3, 4], p=[0.45, 0.32, 0.16, 0.07]))
        chosen = rng.choice(tests.test_code, size=k, replace=False, p=w)
        gross = int(tests.set_index("test_code").loc[chosen, "price"].sum())
        disc_pct = rng.choice([0, 0, 0, 5, 10, 15], p=[0.5, 0.15, 0.1, 0.1, 0.1, 0.05])
        orders.append({
            "order_id": f"O{oid:06d}",
            "patient_id": pid,
            "doctor_id": did,
            "order_datetime": ts,
            "payment_mode": rng.choice(["UPI", "Cash", "Card", "Credit (Corporate)"],
                                       p=[0.55, 0.28, 0.1, 0.07]),
            "gross_amount": gross,
            "discount_amount": round(gross * disc_pct / 100),
        })
        busy = 1.2 if (hour <= 10 or day.dayofweek == 0) else 1.0
        sunday = 1.3 if day.dayofweek == 6 else 1.0
        for code in chosen:
            iid += 1
            t = tests.set_index("test_code").loc[code]
            collected = ts + pd.Timedelta(minutes=int(rng.integers(5, 40)))
            # actual TAT: log-normal around ~75% of target, stretched when busy
            tat_h = t.tat_target_hours * rng.lognormal(np.log(0.62), 0.28) * busy * sunday
            entered = collected + pd.Timedelta(hours=float(tat_h) * 0.85)
            approved = collected + pd.Timedelta(hours=float(tat_h))
            p_abn = {"NS1": 0.18 + 0.25 * (fever_season - 1), "PLT": 0.2 * fever_season,
                     "HBA1C": 0.38, "FBS": 0.3, "VITD": 0.62, "VITB12": 0.35,
                     "LIPID": 0.4, "TSH": 0.17, "CRP": 0.3}.get(code, 0.12)
            items.append({
                "order_item_id": iid,
                "order_id": f"O{oid:06d}",
                "test_code": code,
                "sample_collected_at": collected.floor("min"),
                "result_entered_at": entered.floor("min"),
                "approved_at": approved.floor("min"),
                "is_abnormal": int(rng.random() < min(p_abn, 0.9)),
            })

orders = pd.DataFrame(orders)
items = pd.DataFrame(items)
orders["net_amount"] = orders.gross_amount - orders.discount_amount

tests.drop(columns="weight").to_csv(OUT / "tests.csv", index=False)
doctors.to_csv(OUT / "doctors.csv", index=False)
patients.to_csv(OUT / "patients.csv", index=False)
orders.to_csv(OUT / "orders.csv", index=False, date_format="%Y-%m-%d %H:%M")
items.to_csv(OUT / "order_items.csv", index=False, date_format="%Y-%m-%d %H:%M")
print(f"orders={len(orders)}  order_items={len(items)}  "
      f"patients_used={orders.patient_id.nunique()}  revenue=Rs {orders.net_amount.sum():,}")
