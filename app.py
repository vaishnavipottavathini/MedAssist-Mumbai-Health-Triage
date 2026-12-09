"""Step 3: Flask backend serving ML predictions, MedAssist chatbot, and SQLite appointments."""

from pathlib import Path
import json
import joblib
import pandas as pd
from flask import Flask, jsonify, render_template, request

from chatbot import build_chat_response
from db import cancel_appointment, create_appointment, get_appointments, get_doctors, init_db

BASE_DIR = Path(__file__).resolve().parent
MODEL = joblib.load(BASE_DIR / "ml" / "symptom_model.joblib")

with open(BASE_DIR / "ml" / "symptoms.json", "r", encoding="utf-8") as f:
    SYMPTOMS_META = json.load(f)

with open(BASE_DIR / "data" / "conditions_info.json", "r", encoding="utf-8") as f:
    CONDITIONS_INFO = json.load(f)

SYMPTOM_KEYS = [item["key"] for item in SYMPTOMS_META]

app = Flask(__name__)
init_db()


def run_symptom_prediction(selected_symptoms: list[str]) -> dict:
    """Predict top 3 conditions and attach specialist + precaution guidance."""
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
    recommended_doctors = get_doctors(primary_info["specialist"])

    return {
        "selected_symptoms": clean_symptoms,
        "top_predictions": top_predictions,
        "recommended_specialty": primary_info["specialist"],
        "urgency": primary_info["urgency"],
        "precautions": primary_info["precautions"],
        "recommended_doctors": recommended_doctors,
    }


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/symptoms", methods=["GET"])
def api_symptoms():
    return jsonify({"symptoms": SYMPTOMS_META})


@app.route("/api/predict", methods=["POST"])
def api_predict():
    payload = request.get_json(silent=True) or {}
    symptoms = payload.get("symptoms", [])
    if not symptoms:
        return jsonify({"error": "Please select at least one symptom."}), 400
    result = run_symptom_prediction(symptoms)
    return jsonify(result)


@app.route("/api/chat", methods=["POST"])
def api_chat():
    payload = request.get_json(silent=True) or {}
    message = payload.get("message", "").strip()
    context_symptoms = payload.get("context_symptoms", [])
    if not message:
        return jsonify({"error": "Message cannot be empty."}), 400

    doctors = get_doctors()
    response = build_chat_response(message, context_symptoms, run_symptom_prediction, doctors)
    return jsonify(response)


@app.route("/api/doctors", methods=["GET"])
def api_doctors():
    specialty = request.args.get("specialty")
    return jsonify({"doctors": get_doctors(specialty)})


@app.route("/api/appointments", methods=["GET", "POST"])
def api_appointments():
    if request.method == "GET":
        return jsonify({"appointments": get_appointments()})

    payload = request.get_json(silent=True) or {}
    required = ["patient_name", "patient_age", "patient_phone", "doctor_id", "appointment_date", "appointment_slot"]
    missing = [field for field in required if not str(payload.get(field, "")).strip()]
    if missing:
        return jsonify({"error": f"Missing required fields: {', '.join(missing)}"}), 400

    appt = create_appointment(payload)
    return jsonify({"appointment": appt}), 201


@app.route("/api/appointments/<ticket_code>/cancel", methods=["POST"])
def api_cancel_appointment(ticket_code: str):
    if cancel_appointment(ticket_code):
        return jsonify({"status": "Cancelled", "ticket_code": ticket_code})
    return jsonify({"error": "Appointment ticket not found."}), 404


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
