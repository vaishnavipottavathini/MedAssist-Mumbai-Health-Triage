"""Flask backend serving Patient Auth, Mumbai Area Routing, ML Predictions, Chatbot, and SQLite Appointments."""

from pathlib import Path
import json
import os
import secrets
import joblib
import pandas as pd
from flask import Flask, jsonify, render_template, request, session

from chatbot import build_chat_response
from db import (
    MUMBAI_AREAS,
    authenticate_patient,
    cancel_appointment,
    create_appointment,
    get_appointments,
    get_doctors,
    get_patient_by_id,
    init_db,
    register_patient,
    update_patient_area,
)

BASE_DIR = Path(__file__).resolve().parent
MODEL = joblib.load(BASE_DIR / "ml" / "symptom_model.joblib")

with open(BASE_DIR / "ml" / "symptoms.json", "r", encoding="utf-8") as f:
    SYMPTOMS_META = json.load(f)

with open(BASE_DIR / "data" / "conditions_info.json", "r", encoding="utf-8") as f:
    CONDITIONS_INFO = json.load(f)

SYMPTOM_KEYS = [item["key"] for item in SYMPTOMS_META]

app = Flask(__name__)
app.config["TEMPLATES_AUTO_RELOAD"] = True
app.secret_key = os.environ.get("MEDASSIST_SECRET_KEY") or secrets.token_hex(32)
init_db()


def _current_patient() -> dict | None:
    pid = session.get("patient_db_id")
    if not pid:
        return None
    return get_patient_by_id(int(pid))


def _current_area(explicit_area: str | None = None) -> str:
    if explicit_area:
        return explicit_area
    if session.get("selected_area"):
        return str(session["selected_area"])
    patient = _current_patient()
    if patient and patient.get("area"):
        return str(patient["area"])
    return ""


def run_symptom_prediction(selected_symptoms: list[str], area: str = "") -> dict:
    """Predict top 3 conditions and attach Mumbai area-aware specialist + precaution guidance."""
    clean_symptoms = [s for s in selected_symptoms if s in SYMPTOM_KEYS]
    row = pd.DataFrame([{k: (1 if k in clean_symptoms else 0) for k in SYMPTOM_KEYS}])

    probs = MODEL.predict_proba(row)[0]
    ranked = sorted(zip(MODEL.classes_, probs), key=lambda x: x[1], reverse=True)[:3]

    top_predictions = []
    for cond, prob in ranked:
        info = CONDITIONS_INFO[cond]
        top_predictions.append(
            {
                "condition": cond,
                "confidence": round(float(prob) * 100, 1),
                "specialist": info["specialist"],
                "urgency": info["urgency"],
                "description": info["description"],
            }
        )

    primary_cond = top_predictions[0]["condition"]
    primary_info = CONDITIONS_INFO[primary_cond]
    doc_result = get_doctors(primary_info["specialist"], area=area, include_nearby=False)

    return {
        "selected_symptoms": clean_symptoms,
        "top_predictions": top_predictions,
        "recommended_specialty": primary_info["specialist"],
        "urgency": primary_info["urgency"],
        "precautions": primary_info["precautions"],
        "recommended_doctors": doc_result["doctors"],
        "doctors_fallback_used": doc_result["fallback_used"],
    }


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/me", methods=["GET"])
def api_me():
    patient = _current_patient()
    return jsonify(
        {
            "authenticated": patient is not None,
            "patient": patient,
            "selected_area": _current_area(),
            "areas": MUMBAI_AREAS,
        }
    )


@app.route("/api/register", methods=["POST"])
def api_register():
    payload = request.get_json(silent=True) or {}
    required = ["full_name", "age", "phone", "email", "password"]
    missing = [f for f in required if not str(payload.get(f, "")).strip()]
    if missing:
        return jsonify({"error": f"Please fill in: {', '.join(missing)}"}), 400
    if len(str(payload.get("password", ""))) < 6:
        return jsonify({"error": "Password must be at least 6 characters."}), 400

    patient, err = register_patient(payload)
    if err:
        return jsonify({"error": err}), 409

    session["patient_db_id"] = patient["id"]
    if patient.get("area"):
        session["selected_area"] = patient["area"]
    return jsonify({"patient": patient}), 201


@app.route("/api/login", methods=["POST"])
def api_login():
    payload = request.get_json(silent=True) or {}
    identifier = str(payload.get("identifier", "")).strip()
    password = str(payload.get("password", ""))
    if not identifier or not password:
        return jsonify({"error": "Please enter both Patient ID / Email and Password."}), 400

    patient = authenticate_patient(identifier, password)
    if not patient:
        return jsonify({"error": "Invalid Patient ID / Email or Password."}), 401

    session["patient_db_id"] = patient["id"]
    if patient.get("area"):
        session["selected_area"] = patient["area"]
    return jsonify({"patient": patient, "selected_area": _current_area()})


@app.route("/api/logout", methods=["POST"])
def api_logout():
    session.clear()
    return jsonify({"status": "logged_out"})


@app.route("/api/location", methods=["POST"])
def api_location():
    payload = request.get_json(silent=True) or {}
    area = str(payload.get("area", "")).strip()
    valid = MUMBAI_AREAS + ["All"]
    matched = next((a for a in valid if a.lower() == area.lower()), None)
    if not matched:
        return jsonify({"error": "Please select a valid Mumbai location."}), 400

    session["selected_area"] = matched
    patient = _current_patient()
    if patient:
        update_patient_area(patient["id"], matched)
    return jsonify({"area": matched})


@app.route("/api/areas", methods=["GET"])
def api_areas():
    return jsonify({"areas": MUMBAI_AREAS})


@app.route("/api/symptoms", methods=["GET"])
def api_symptoms():
    return jsonify({"symptoms": SYMPTOMS_META})


@app.route("/api/predict", methods=["POST"])
def api_predict():
    payload = request.get_json(silent=True) or {}
    symptoms = payload.get("symptoms", [])
    if not symptoms:
        return jsonify({"error": "Please select at least one symptom."}), 400
    area = _current_area(payload.get("area"))
    result = run_symptom_prediction(symptoms, area=area)
    return jsonify(result)


@app.route("/api/chat", methods=["POST"])
def api_chat():
    payload = request.get_json(silent=True) or {}
    message = payload.get("message", "").strip()
    context_symptoms = payload.get("context_symptoms", [])
    if not message:
        return jsonify({"error": "Message cannot be empty."}), 400

    area = _current_area(payload.get("area"))
    all_doctors = get_doctors()["doctors"]
    response = build_chat_response(
        message,
        context_symptoms,
        lambda syms: run_symptom_prediction(syms, area=area),
        all_doctors,
        area=area,
    )
    return jsonify(response)


@app.route("/api/doctors", methods=["GET"])
def api_doctors():
    specialty = request.args.get("specialty")
    area = _current_area(request.args.get("area"))
    include_nearby = request.args.get("include_nearby", "false").lower() == "true"
    result = get_doctors(specialty=specialty, area=area, include_nearby=include_nearby)
    return jsonify(result | {"area": area})


@app.route("/api/appointments", methods=["GET", "POST"])
def api_appointments():
    patient = _current_patient()
    if not patient:
        return jsonify({"error": "Please sign in as a patient first."}), 401

    if request.method == "GET":
        return jsonify({"appointments": get_appointments(patient["id"])})

    payload = request.get_json(silent=True) or {}
    required = ["patient_name", "patient_age", "patient_phone", "doctor_id", "appointment_date", "appointment_slot"]
    missing = [field for field in required if not str(payload.get(field, "")).strip()]
    if missing:
        return jsonify({"error": f"Missing required fields: {', '.join(missing)}"}), 400

    appt = create_appointment(payload, patient_user_id=patient["id"])
    return jsonify({"appointment": appt}), 201


@app.route("/api/appointments/<ticket_code>/cancel", methods=["POST"])
def api_cancel_appointment(ticket_code: str):
    patient = _current_patient()
    if not patient:
        return jsonify({"error": "Please sign in as a patient first."}), 401
    if cancel_appointment(ticket_code, patient_user_id=patient["id"]):
        return jsonify({"status": "Cancelled", "ticket_code": ticket_code})
    return jsonify({"error": "Appointment ticket not found."}), 404


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
