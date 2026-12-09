"""Generate symptom-disease training data and train the RandomForest symptom classifier."""

from pathlib import Path
import json
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score
from sklearn.model_selection import train_test_split


def build_symptom_catalog(conditions_info: dict) -> list[str]:
    """Extract sorted unique symptom names across all conditions."""
    symptoms = set()
    for info in conditions_info.values():
        symptoms.update(info["core_symptoms"])
        symptoms.update(info["optional_symptoms"])
    return sorted(symptoms)


def generate_dataset(conditions_info: dict, all_symptoms: list[str], samples_per_condition: int = 300) -> pd.DataFrame:
    """Create a realistic patient-symptom dataset with natural variation."""
    rng = np.random.default_rng(42)
    rows = []

    for condition, info in conditions_info.items():
        core = info["core_symptoms"]
        optional = info["optional_symptoms"]
        other = [s for s in all_symptoms if s not in core and s not in optional]

        for _ in range(samples_per_condition):
            row = {s: 0 for s in all_symptoms}
            # Patient presents with most core symptoms (at least 2)
            n_core = int(rng.integers(max(2, len(core) - 1), len(core) + 1))
            for s in rng.choice(core, size=min(n_core, len(core)), replace=False):
                row[s] = 1
            # Optional related symptoms (~45% chance each)
            for s in optional:
                if rng.random() < 0.45:
                    row[s] = 1
            # Occasional unrelated mild symptom (~3% noise)
            if other and rng.random() < 0.15:
                row[rng.choice(other)] = 1

            row["condition"] = condition
            rows.append(row)

    return pd.DataFrame(rows)


def main() -> None:
    base_dir = Path(__file__).resolve().parent.parent
    data_dir = base_dir / "data"
    ml_dir = base_dir / "ml"
    ml_dir.mkdir(parents=True, exist_ok=True)

    with open(data_dir / "conditions_info.json", "r", encoding="utf-8") as f:
        conditions_info = json.load(f)

    all_symptoms = build_symptom_catalog(conditions_info)
    df = generate_dataset(conditions_info, all_symptoms, samples_per_condition=300)
    df.to_csv(data_dir / "symptom_disease_dataset.csv", index=False)

    X = df[all_symptoms]
    y = df["condition"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=42
    )

    model = RandomForestClassifier(n_estimators=200, random_state=42, n_jobs=-1)
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    acc = accuracy_score(y_test, y_pred)

    joblib.dump(model, ml_dir / "symptom_model.joblib")
    symptom_meta = [
        {"key": s, "label": s.replace("_", " ").title()} for s in all_symptoms
    ]
    with open(ml_dir / "symptoms.json", "w", encoding="utf-8") as f:
        json.dump(symptom_meta, f, indent=2)

    print(f"Dataset rows  : {len(df):,} ({len(conditions_info)} conditions, {len(all_symptoms)} symptoms)")
    print(f"Test Accuracy : {acc:.2%}")

    # Quick sanity check
    sample = pd.DataFrame([{s: (1 if s in {"throbbing_headache", "nausea", "light_sensitivity"} else 0) for s in all_symptoms}])
    probs = model.predict_proba(sample)[0]
    top3 = sorted(zip(model.classes_, probs), key=lambda x: x[1], reverse=True)[:3]
    print("Sanity test ['throbbing_headache', 'nausea', 'light_sensitivity']:")
    for name, p in top3:
        print(f"  - {name}: {p:.1%}")


if __name__ == "__main__":
    main()
