"""Flask backend for MedAssist Mumbai: Auth, Locations/Map, Triage & Vitals, ICS Calendar, Chatbot, and Admin."""

from datetime import datetime, timedelta
from pathlib import Path
import json
import os
import random
import secrets
import joblib
import pandas as pd
from flask import Flask, Response, jsonify, render_template, request, session

from chatbot import build_chat_response
from db import (
    AREA_COORDS,
    MUMBAI_AREAS,
    MUMBAI_LOCATIONS,
    authenticate_patient,
    create_appointment,
    detect_nearest_area,
    get_admin_analytics,
    get_appointment_by_ticket,
    get_appointments,
    get_doctors,
    get_or_create_patient_by_phone,
    get_patient_by_id,
    get_patient_vitals,
    get_triage_records,
    init_db,
    register_patient,
    save_patient_vital,
    save_triage_record,
    update_appointment_status,
    update_patient_area,
)

BASE_DIR = Path(__file__).resolve().parent
MODEL = joblib.load(BASE_DIR / "ml" / "symptom_model.joblib")

with open(BASE_DIR / "ml" / "symptoms.json", "r", encoding="utf-8") as f:
    SYMPTOMS_META = json.load(f)

with open(BASE_DIR / "data" / "conditions_info.json", "r", encoding="utf-8") as f:
    CONDITIONS_INFO = json.load(f)

SYMPTOM_KEYS = [item["key"] for item in SYMPTOMS_META]
ADMIN_ID = os.environ.get("MEDASSIST_ADMIN_ID", "ADMIN-01")
ADMIN_PASSWORD = os.environ.get("MEDASSIST_ADMIN_PW", "admin123")

app = Flask(__name__)
app.config["TEMPLATES_AUTO_RELOAD"] = True
app.secret_key = os.environ.get("MEDASSIST_SECRET_KEY") or secrets.token_hex(32)
init_db()


def _current_patient() -> dict | None:
    pid = session.get("patient_db_id")
    return get_patient_by_id(int(pid)) if pid else None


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
    clean_symptoms = [s for s in selected_symptoms if s in SYMPTOM_KEYS]
    if not clean_symptoms:
        clean_symptoms = ["low_fever"]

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
    area_docs = get_doctors(area=area, include_nearby=True)["doctors"]
    area_lower = area.strip().lower() if area and area.lower() != "all" else ""
    ordered_docs = sorted(
        area_docs,
        key=lambda d: (
            0 if (not area_lower or d["area"].lower() == area_lower) else 1,
            0 if d["specialty"] == primary_info["specialist"] else 1,
            d["distance_km"],
        ),
    )
    in_area_spec = [
        d for d in ordered_docs
        if (not area_lower or d["area"].lower() == area_lower) and d["specialty"] == primary_info["specialist"]
    ]
    lat, lng = AREA_COORDS.get(area, (19.1364, 72.8296))

    return {
        "selected_symptoms": clean_symptoms,
        "top_predictions": top_predictions,
        "recommended_specialty": primary_info["specialist"],
        "urgency": primary_info["urgency"],
        "precautions": primary_info["precautions"],
        "recommended_doctors": ordered_docs[:6],
        "doctors_fallback_used": len(in_area_spec) == 0,
        "area_center": {"lat": lat, "lng": lng},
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
            "is_admin": bool(session.get("is_admin", False)),
            "guest_mode": bool(session.get("guest_mode", False)),
            "patient": patient,
            "selected_area": _current_area(),
            "areas": MUMBAI_AREAS,
            "locations": MUMBAI_LOCATIONS,
            "gemini_enabled": bool(os.environ.get("GEMINI_API_KEY", "").strip()),
        }
    )


@app.route("/api/guest", methods=["POST"])
def api_guest():
    session["guest_mode"] = True
    return jsonify({"guest_mode": True})


@app.route("/api/otp/send", methods=["POST"])
def api_otp_send():
    payload = request.get_json(silent=True) or {}
    digits = "".join(ch for ch in str(payload.get("phone", "")) if ch.isdigit())
    if len(digits) < 10:
        return jsonify({"error": "Please enter a valid 10-digit +91 mobile number."}), 400
    phone = digits[-10:]
    otp = f"{random.randint(1000, 9999)}"
    session["pending_otp_phone"] = phone
    session["pending_otp_code"] = otp
    return jsonify({"ok": True, "phone": phone, "demo_otp": otp})


@app.route("/api/otp/verify", methods=["POST"])
def api_otp_verify():
    payload = request.get_json(silent=True) or {}
    digits = "".join(ch for ch in str(payload.get("phone", "")) if ch.isdigit())[-10:]
    otp = str(payload.get("otp", "")).strip()
    if not session.get("pending_otp_code") or digits != session.get("pending_otp_phone") or otp != session.get("pending_otp_code"):
        return jsonify({"error": "Invalid OTP code. Please check and try again."}), 401

    patient = get_or_create_patient_by_phone(digits, area=_current_area())
    session["patient_db_id"] = patient["id"]
    session["guest_mode"] = False
    session.pop("pending_otp_phone", None)
    session.pop("pending_otp_code", None)
    if patient.get("area") and not session.get("selected_area"):
        session["selected_area"] = patient["area"]
    return jsonify({"patient": patient, "selected_area": _current_area()})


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
    session["guest_mode"] = False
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
    session["guest_mode"] = False
    if patient.get("area") and not session.get("selected_area"):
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
    matched = next((a for a in (MUMBAI_AREAS + ["All"]) if a.lower() == area.lower()), None)
    if not matched:
        return jsonify({"error": "Please select a valid Mumbai location."}), 400
    session["selected_area"] = matched
    patient = _current_patient()
    if patient:
        update_patient_area(patient["id"], matched)
    loc_obj = next((l for l in MUMBAI_LOCATIONS if l["area"] == matched), None)
    return jsonify({"area": matched, "location": loc_obj})


@app.route("/api/locations/detect", methods=["POST"])
def api_detect_location():
    payload = request.get_json(silent=True) or {}
    lat = payload.get("lat")
    lng = payload.get("lng")
    nearest = detect_nearest_area(float(lat), float(lng)) if (lat is not None and lng is not None) else MUMBAI_LOCATIONS[0]
    session["selected_area"] = nearest["area"]
    patient = _current_patient()
    if patient:
        update_patient_area(patient["id"], nearest["area"])
    return jsonify({"area": nearest["area"], "location": nearest})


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

    # Auto-save triage assessment if signed in
    patient = _current_patient()
    if patient:
        top = result["top_predictions"][0]
        urgency = payload.get("final_urgency") or result["urgency"]
        saved = save_triage_record(
            patient["id"],
            {
                "area": area or "Mumbai",
                "symptoms_summary": ", ".join(s.replace("_", " ") for s in result["selected_symptoms"]),
                "predicted_condition": top["condition"],
                "confidence": top["confidence"],
                "urgency": urgency,
                "recommended_specialty": result["recommended_specialty"],
                "severity": payload.get("severity", "Moderate"),
                "duration": payload.get("duration", "1-3 days"),
            },
        )
        result["saved_record"] = saved

    return jsonify(result)


@app.route("/api/triage-history", methods=["GET", "POST"])
def api_triage_history():
    patient = _current_patient()
    if not patient:
        return jsonify({"error": "Sign in to view or save triage history."}), 401
    if request.method == "GET":
        return jsonify({"records": get_triage_records(patient["id"])})
    payload = request.get_json(silent=True) or {}
    rec = save_triage_record(patient["id"], payload)
    return jsonify({"record": rec}), 201


@app.route("/api/vitals", methods=["GET", "POST"])
def api_vitals():
    patient = _current_patient()
    if not patient:
        return jsonify({"error": "Sign in to log or view vitals."}), 401
    if request.method == "GET":
        return jsonify({"vitals": get_patient_vitals(patient["id"])})
    payload = request.get_json(silent=True) or {}
    if not any(str(payload.get(k, "")).strip() for k in ("temperature_f", "bp", "heart_rate", "notes")):
        return jsonify({"error": "Please enter at least one vital measurement or note."}), 400
    vital = save_patient_vital(patient["id"], payload)
    return jsonify({"vital": vital}), 201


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
    lat, lng = AREA_COORDS.get(area, (19.1364, 72.8296))
    return jsonify(result | {"area": area, "area_center": {"lat": lat, "lng": lng}})


@app.route("/api/appointments", methods=["GET", "POST"])
def api_appointments():
    patient = _current_patient()
    if not patient:
        return jsonify({"error": "Please sign in with Mobile OTP or Email to book or view records."}), 401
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
        return jsonify({"error": "Please sign in first."}), 401
    if update_appointment_status(ticket_code, "Cancelled", patient_user_id=patient["id"]):
        return jsonify({"status": "Cancelled", "ticket_code": ticket_code})
    return jsonify({"error": "Appointment ticket not found."}), 404


@app.route("/api/appointments/<ticket_code>/ics", methods=["GET"])
def api_appointment_ics(ticket_code: str):
    """Generate a downloadable .ics calendar reminder file for an appointment."""
    appt = get_appointment_by_ticket(ticket_code)
    if not appt:
        return jsonify({"error": "Appointment not found."}), 404

    try:
        dt = datetime.strptime(f"{appt['appointment_date']} {appt['appointment_slot']}", "%Y-%m-%d %I:%M %p")
    except ValueError:
        dt = datetime.now() + timedelta(days=1)
    dt_end = dt + timedelta(minutes=30)

    ics_content = "\r\n".join(
        [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//MedAssist Mumbai//Health Triage//EN",
            "BEGIN:VEVENT",
            f"UID:{appt['ticket_code']}@medassist.in",
            f"DTSTAMP:{datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')}",
            f"DTSTART:{dt.strftime('%Y%m%dT%H%M%S')}",
            f"DTEND:{dt_end.strftime('%Y%m%dT%H%M%S')}",
            f"SUMMARY:MedAssist: {appt['doctor_name']} ({appt['specialty']})",
            f"LOCATION:{appt.get('hospital_name') or appt['doctor_name']}, {appt['location']}",
            f"DESCRIPTION:Ticket {appt['ticket_code']} | Condition: {appt.get('predicted_condition') or 'Consultation'} | Symptoms: {appt.get('symptoms_summary') or 'N/A'}",
            "END:VEVENT",
            "END:VCALENDAR",
            "",
        ]
    )
    return Response(
        ics_content,
        mimetype="text/calendar",
        headers={"Content-Disposition": f"attachment; filename=MedAssist_{appt['ticket_code']}.ics"},
    )


# --- UPGRADE 5: DOCTOR / CLINIC ADMIN DASHBOARD ---
@app.route("/api/admin/login", methods=["POST"])
def api_admin_login():
    payload = request.get_json(silent=True) or {}
    admin_id = str(payload.get("admin_id", "")).strip()
    password = str(payload.get("password", ""))
    if admin_id != ADMIN_ID or password != ADMIN_PASSWORD:
        return jsonify({"error": "Invalid Admin ID or Password (Demo: ADMIN-01 / admin123)."}), 401
    session["is_admin"] = True
    return jsonify({"is_admin": True, "admin_id": ADMIN_ID})


@app.route("/api/admin/logout", methods=["POST"])
def api_admin_logout():
    session.pop("is_admin", None)
    return jsonify({"is_admin": False})


@app.route("/api/admin/dashboard", methods=["GET"])
def api_admin_dashboard():
    if not session.get("is_admin"):
        return jsonify({"error": "Admin sign-in required."}), 401
    data = get_admin_analytics()
    area_filter = request.args.get("area", "").strip()
    status_filter = request.args.get("status", "").strip()
    appts = data["appointments"]
    if area_filter and area_filter != "All":
        appts = [a for a in appts if (a.get("doctor_area") or "").lower() == area_filter.lower()]
    if status_filter and status_filter != "All":
        appts = [a for a in appts if a["status"].lower() == status_filter.lower()]
    data["appointments"] = appts
    return jsonify(data)


@app.route("/api/admin/appointments/<ticket_code>/status", methods=["POST"])
def api_admin_update_status(ticket_code: str):
    if not session.get("is_admin"):
        return jsonify({"error": "Admin sign-in required."}), 401
    payload = request.get_json(silent=True) or {}
    new_status = str(payload.get("status", "")).strip()
    if new_status not in {"Confirmed", "Completed", "Cancelled"}:
        return jsonify({"error": "Invalid status."}), 400
    if update_appointment_status(ticket_code, new_status):
        return jsonify({"ticket_code": ticket_code, "status": new_status})
    return jsonify({"error": "Ticket not found."}), 404


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
