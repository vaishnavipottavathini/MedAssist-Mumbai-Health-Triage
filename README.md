# MedAssist — Smart Healthcare Symptom Checker & Appointment Portal

**Live Website:** https://vaishnavi6.pythonanywhere.com

An interactive full-stack healthcare triage web application combining **Patient Authentication**, a **Mumbai Area Selector** (Worli, Lower Parel, Dadar, Bandra, Andheri, Powai, Colaba), a **Machine Learning Symptom Classifier**, an **AI Triage Chatbot**, and **SQLite Appointment Booking** with printable pre-visit medical summary tickets.

---

## Key Features

1. **ML Symptom Checker**
   - Multi-symptom selection with live search across **45 symptoms**.
   - Powered by a **Random Forest Classifier** (`scikit-learn`) trained on 3,600 patient-symptom profiles covering **12 conditions** (**99.86%** held-out test accuracy).
   - Outputs **Top 3 possible conditions** with confidence bars, **Urgency Level** (`Low / Medium / High`), **Safe Precautions**, and **Recommended Specialist**.

2. **MedAssist AI Triage Chatbot**
   - Understands natural-language symptom descriptions (e.g., *"I have a throbbing headache and nausea"*).
   - Detects emergency red flags (`chest pain`, `difficulty breathing`, `fainting`, `confusion`) and prioritizes urgent safety alerts.
   - Asks targeted follow-up questions with quick-reply chips and links directly to matching specialists.
   - Runs **100% offline** with zero external API keys required for reliable live demos.

3. **Patient Login & Mumbai Location-Based Doctor Showcase (SQLite)**
   - Secure Patient Registration & Login (`Patient ID` like `PAT-1001` or email + hashed password; includes 1-click Demo Account `PAT-1001` / `medassist123`).
   - Blinkit/Zepto-style **Mumbai Location Selector** (`Worli`, `Lower Parel`, `Dadar`, `Bandra`, `Andheri`, `Powai`, `Colaba`) filtering **22 specialists across 8 departments** by neighborhood.
   - Interactive **Doctor Showcase Carousel** with elevated active specialist card, slot booking, unique ticket codes (`MED-2026-1001`), and cancellation.

4. **Printable Pre-Visit Summary Report**
   - Generates a clean, print-ready / Save-as-PDF ticket containing patient details, doctor schedule, predicted assessment, urgency, and reported symptoms.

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
