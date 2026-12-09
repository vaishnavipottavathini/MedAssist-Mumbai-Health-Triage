# TY Final Year Project Synopsis

## Project Title
**MedAssist: Smart Healthcare Symptom Checker, Triage Chatbot & Appointment Portal**

---

## 1. Problem Statement
Patients often struggle to identify which medical specialist to consult for everyday symptoms, leading to delayed care, unnecessary emergency room visits, or misbooked appointments. Clinics also spend significant time collecting basic symptom histories at reception before a consultation begins.

## 2. Objective
To design and develop an end-to-end web portal that:
1. Accepts patient symptoms through both a structured **ML Symptom Checker** and a conversational **AI Triage Chatbot**.
2. Predicts top likely conditions with confidence scores, urgency levels, and safe preliminary precautions.
3. Recommends the appropriate medical specialist and enables instant **Appointment Booking** backed by a relational database.
4. Produces a **Printable Pre-Visit Summary Ticket** to streamline doctor-patient communication.

## 3. Proposed System & Modules
- **Module 1 — Machine Learning Triage Engine (`ml/train_model.py`):**  
  Trains a Random Forest Classifier across 45 symptoms and 12 common conditions (3,600 records, 99.86% test accuracy) to rank the top 3 likely conditions and assign urgency levels (`Low`, `Medium`, `High`).
- **Module 2 — Conversational MedAssist Chatbot (`chatbot.py`):**  
  Extracts symptoms from natural-language text using phrase/synonym matching, detects critical emergency red flags first, asks clarifying follow-up questions, and integrates with the ML model to recommend specialists.
- **Module 3 — Doctor Directory & Appointment Management (`db.py`):**  
  Uses SQLite (`medassist.db`) to store specialist profiles across 8 departments and persist confirmed/cancelled appointments with unique booking IDs (`MED-2026-XXXX`).
- **Module 4 — Web Interface & Pre-Visit Report (`templates/index.html`, `static/`):**  
  Responsive single-page tabbed portal with live symptom filtering, interactive chat bubbles, specialty filters, and a print-ready pre-visit medical summary ticket.

## 4. Technology Stack
- **Frontend:** HTML5, CSS3, JavaScript
- **Backend:** Python 3, Flask REST API
- **Machine Learning:** `scikit-learn` (Random Forest), `pandas`, `numpy`, `joblib`
- **Database:** SQLite

## 5. Expected Outcomes & Future Scope
- **Outcome:** Faster preliminary symptom awareness, accurate specialist routing, persistent booking records, and a printable pre-visit summary report.
- **Future Scope:** Integration with hospital Electronic Health Records (EHR), doctor login dashboards, SMS/email appointment reminders, and multi-language voice input.
