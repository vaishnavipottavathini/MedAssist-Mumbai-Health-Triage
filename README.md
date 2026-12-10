# MedAssist — Smart Healthcare Symptom Checker & Appointment Portal

**Live Website:** https://vaishnavi6.pythonanywhere.com

An interactive full-stack healthcare triage web application combining **+91 Mobile OTP & Guest Quick Triage**, a **Blinkit/Zepto-Style Mumbai Location & Pincode Picker**, a **5-Step Guided ML Symptom Checker**, an **AI Triage Chatbot**, and **Verified Mumbai Hospital/Clinic Routing** with printable pre-visit medical reports.

---

## Key Features

1. **Frictionless Patient Access (+91 OTP, Email & Guest Triage)**
   - **Mobile OTP Login (`+91`):** Quick phone OTP flow (with instant demo OTP verification) alongside Email/Password login and `PAT-1001` demo access.
   - **Continue as Guest for Quick Triage:** Zero login wall for urgent symptom checking; prompts sign-in only when saving reports or booking clinic appointments.
   - **Emergency Helpline (108):** Always accessible **Call 108** button in the header and triage results.

2. **Blinkit / Zepto-Style Mumbai Location & Pincode Picker**
   - Persistent top-left neighborhood selector with **One-Tap GPS Auto-Detect** and pincode/area search (`Andheri West 400053`, `Bandra West 400050`, `Powai 400076`, `Dadar 400014`, `Worli 400018`, `Lower Parel 400013`, `Colaba 400005`, `Borivali West 400092`).
   - Routes **26 verified Mumbai doctors/hospitals across 8 departments** prioritizing the patient's selected neighborhood.

3. **5-Step Guided Symptom Checker (Random Forest ML)**
   - Step-by-step guided triage covering primary concern, **45 symptoms**, severity (`Mild / Moderate / High`), duration, and red-flag screening.
   - Powered by a **Random Forest Classifier** (`scikit-learn`) trained on 3,600 patient records across **12 conditions** (**99.86%** held-out test accuracy).
   - Displays urgency guidance, **Nearby Verified Hospitals & Clinics**, neighborhood map, precautions, and **Download Triage Summary (PDF)**.

4. **MedAssist AI Triage Chatbot & SQLite Health Records**
   - Offline NLP triage chatbot detecting red flags and routing directly to nearby Mumbai specialists.
   - Saves booked appointments (`MED-2026-XXXX`) per patient in SQLite (`medassist.db`) with cancellation and printable pre-visit tickets.

---

## Tech Stack
- **Backend:** Python, Flask
- **Machine Learning:** `scikit-learn` (`RandomForestClassifier`), `pandas`, `numpy`, `joblib`
- **Database:** SQLite (`medassist.db`)
- **Frontend:** HTML5, CSS3, Vanilla JavaScript (with `@media print` report layout)

---

## Project Structure
```text
Smart Healthcare Portal/
├── app.py                  # Flask server & REST APIs
├── chatbot.py              # MedAssist conversational triage & red-flag engine
├── db.py                   # SQLite schema, doctor seeding & appointment CRUD
├── requirements.txt        # Python dependencies
├── SYNOPSIS.md             # TY Final Year Project proposal / abstract
├── data/
│   ├── conditions_info.json
│   └── symptom_disease_dataset.csv
├── ml/
│   ├── train_model.py      # Dataset generator & RandomForest trainer
│   ├── symptom_model.joblib
│   └── symptoms.json
├── templates/
│   └── index.html          # Main multi-tab web application
└── static/
    ├── style.css
    └── app.js
```

---

## How to Run Locally

```bash
pip install -r requirements.txt
python ml/train_model.py   # Optional: regenerates dataset & model
python app.py
```
Then open **`http://127.0.0.1:5000`** in your browser.

> **Disclaimer:** MedAssist is built for educational triage and appointment routing demonstration only and does not replace professional medical advice.
