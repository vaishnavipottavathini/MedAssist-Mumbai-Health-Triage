"""MedAssist conversational triage engine (runs offline with ML predictions + symptom NLP)."""

import json
import os
import re
import urllib.error
import urllib.request

# Map natural everyday phrases to the model's exact 45 symptom keys
SYNONYM_MAP = {
    "throbbing_headache": ["throbbing", "pounding head", "one side head", "migraine", "severe headache"],
    "headache": ["headache", "head ache", "head pain", "head hurts", "pain in head"],
    "light_sensitivity": ["light hurts", "sensitive to light", "bright light", "photophobia"],
    "blurred_vision": ["blurry", "blurred vision", "blur vision", "cant see clearly", "double vision"],
    "eye_strain": ["eye strain", "screen pain", "tired eyes"],
    "neck_stiffness": ["stiff neck", "neck pain", "neck stiff", "shoulder tension"],
    "high_fever": ["high fever", "102", "103", "104", "burning up", "very hot"],
    "low_fever": ["mild fever", "low fever", "slight fever", "99", "100", "feverish", "fever"],
    "chills": ["chills", "shivering", "feeling cold", "shaking"],
    "body_ache": ["body ache", "body pain", "muscle ache", "aches", "sore body"],
    "fatigue": ["tired", "fatigue", "exhausted", "weak", "weakness", "no energy"],
    "runny_nose": ["runny nose", "nose running", "watery nose", "cold"],
    "nasal_congestion": ["blocked nose", "stuffy nose", "congestion", "cant breathe through nose"],
    "sneezing": ["sneezing", "sneeze", "sneezes"],
    "sore_throat": ["sore throat", "throat pain", "scratchy throat", "throat hurts"],
    "mild_cough": ["mild cough", "slight cough", "coughing", "cough"],
    "dry_cough": ["dry cough", "hacking cough", "non stop cough"],
    "wheezing": ["wheezing", "whistling breath", "wheeze"],
    "shortness_of_breath": ["shortness of breath", "hard to breathe", "cant breathe", "difficulty breathing", "breathless"],
    "chest_tightness": ["tight chest", "chest tightness", "heavy chest"],
    "nausea": ["nausea", "nauseous", "feel like vomiting", "queasy", "sick to stomach"],
    "vomiting": ["vomiting", "vomit", "throwing up", "threw up", "puking"],
    "diarrhea": ["diarrhea", "loose motion", "loose motions", "watery stool", "upset stomach"],
    "abdominal_pain": ["stomach pain", "stomach ache", "abdominal pain", "belly pain", "cramps", "tummy ache"],
    "loss_of_appetite": ["no appetite", "dont feel like eating", "loss of appetite", "not hungry"],
    "heartburn": ["heartburn", "acidity", "burning chest", "acid reflux", "burning after eating"],
    "acid_taste": ["sour taste", "acid taste", "bitter taste", "regurgitation"],
    "bloating": ["bloating", "bloated", "gas", "gassy", "full stomach"],
    "itchy_eyes": ["itchy eyes", "eyes itching", "rubbing eyes"],
    "red_eyes": ["red eyes", "pink eye", "bloodshot eyes", "red eye"],
    "watery_eyes": ["watery eyes", "tearing", "eyes watering"],
    "eye_discharge": ["eye discharge", "sticky eyes", "crusty eyes", "pus in eye"],
    "skin_rash": ["rash", "skin rash", "bumps", "hives", "spots on skin"],
    "itching": ["itching", "itchy", "scratching", "itch"],
    "dry_skin": ["dry skin", "flaky skin", "peeling skin", "cracked skin"],
    "redness": ["redness", "red skin", "inflamed skin"],
    "burning_sensation": ["burning skin", "skin burns", "stinging skin"],
    "burning_urination": ["burning pee", "burning urination", "painful urination", "burns when peeing"],
    "frequent_urination": ["peeing often", "frequent urination", "keep going to bathroom", "urinating a lot"],
    "pelvic_pain": ["pelvic pain", "lower belly pain", "bladder pain"],
    "back_pain": ["back pain", "lower back", "flank pain"],
    "dizziness": ["dizzy", "dizziness", "lightheaded", "spinning", "vertigo"],
    "dry_mouth": ["dry mouth", "parched", "sticky mouth"],
    "excessive_thirst": ["very thirsty", "excessive thirst", "always thirsty", "dehydrated"],
}

EMERGENCY_PHRASES = [
    "chest pain",
    "severe chest",
    "cant breathe",
    "can't breathe",
    "shortness of breath",
    "difficulty breathing",
    "unconscious",
    "fainting",
    "passed out",
    "confusion",
    "slurred speech",
    "severe bleeding",
    "suicidal",
]

FOLLOWUP_HINTS = {
    "headache": ["throbbing_headache", "nausea", "light_sensitivity", "neck_stiffness"],
    "low_fever": ["body_ache", "chills", "runny_nose", "sore_throat", "dry_cough"],
    "high_fever": ["body_ache", "chills", "dry_cough", "fatigue"],
    "abdominal_pain": ["nausea", "vomiting", "diarrhea", "heartburn", "bloating"],
    "nausea": ["vomiting", "diarrhea", "abdominal_pain", "throbbing_headache"],
    "sneezing": ["runny_nose", "itchy_eyes", "nasal_congestion", "sore_throat"],
    "itchy_eyes": ["red_eyes", "watery_eyes", "sneezing", "eye_discharge"],
    "skin_rash": ["itching", "dry_skin", "redness"],
    "dizziness": ["dry_mouth", "excessive_thirst", "fatigue", "nausea"],
    "burning_urination": ["frequent_urination", "pelvic_pain", "low_fever"],
}


def extract_symptoms(text: str, valid_keys: set[str]) -> list[str]:
    """Extract canonical symptom keys from free-text patient messages."""
    cleaned = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    found: list[str] = []

    for key, phrases in SYNONYM_MAP.items():
        if key not in valid_keys:
            continue
        # Match exact key words or any synonym phrase
        readable = key.replace("_", " ")
        candidates = [readable] + phrases
        for phrase in candidates:
            if re.search(rf"\b{re.escape(phrase)}\b", cleaned):
                if key not in found:
                    found.append(key)
                break
    return found


def _ask_gemini_optional(message: str, area: str) -> str | None:
    """Optionally enhance general Q&A using GEMINI_API_KEY if configured; return None offline."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    prompt = (
        "You are MedAssist, a concise, empathetic medical triage assistant for Mumbai patients. "
        f"Patient selected area: {area or 'Mumbai'}. Keep answers under 70 words, share safe general precautions, "
        "never prescribe prescription drugs, and advise calling 108 for emergencies.\n\n"
        f"User question: {message}"
    )
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={api_key}"
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
            return f"{text}\n\n*(Enhanced with Gemini AI • Educational guidance only)*"
    except (urllib.error.URLError, KeyError, IndexError, TimeoutError):
        return None


def build_chat_response(
    message: str,
    context_symptoms: list[str],
    predict_fn,
    doctors: list[dict],
    area: str = "",
) -> dict:
    """Generate a structured response for the MedAssist chatbot."""
    text = message.strip()
    lower = text.lower()
    valid_keys = set(SYNONYM_MAP.keys())

    # 1. Check emergency red flags first
    if any(p in lower for p in EMERGENCY_PHRASES):
        return {
            "reply": (
                "⚠️ **Urgent Safety Alert:** Symptoms like chest pain, severe trouble breathing, "
                "fainting, or sudden confusion can indicate a medical emergency. "
                "Please call local emergency services (**108 / 112**) or visit the nearest hospital ER immediately."
            ),
            "urgency": "High",
            "detected_symptoms": context_symptoms,
            "quick_replies": ["Show Pulmonologist", "Book General Physician", "Start Over"],
            "recommended_specialty": "Pulmonologist",
        }

    # 2. Reset conversation
    if lower in {"start over", "reset", "clear", "new chat"}:
        return {
            "reply": (
                "No problem—let's start fresh! Tell me what symptoms you're experiencing "
                "(for example: *\"I have a throbbing headache and nausea\"* or *\"fever and body ache\"*)."
            ),
            "detected_symptoms": [],
            "quick_replies": [
                "Fever and body ache",
                "Throbbing headache & nausea",
                "Heartburn after meals",
                "Itchy skin rash",
            ],
        }

    # 3. Greeting or help
    if lower in {"hi", "hello", "hey", "help", "hii"}:
        return {
            "reply": (
                "Hello! I'm **MedAssist**, your health triage assistant. 👋\n\n"
                "Describe how you're feeling in plain words, and I'll help check likely conditions, "
                "share safe precautions, and recommend the right specialist to book."
            ),
            "detected_symptoms": context_symptoms,
            "quick_replies": [
                "Runny nose & sneezing",
                "Throbbing headache & light sensitivity",
                "Stomach pain & nausea",
                "Show available doctors",
            ],
        }

    # 4. Doctor directory / booking inquiry (or "Show <Specialty>")
    all_specs = {d["specialty"] for d in doctors}
    matched_spec = next((s for s in all_specs if s.lower() in lower), None)
    if matched_spec or "doctor" in lower or "specialist" in lower or "book" in lower:
        spec_docs = [d for d in doctors if d["specialty"] == matched_spec] if matched_spec else doctors
        area_label = area.strip() if area and area.lower() != "all" else ""
        if area_label:
            local_docs = [d for d in spec_docs if d["area"].lower() == area_label.lower()]
            if local_docs:
                heading = f"Here are available **{matched_spec or 'Mumbai'}** doctors in **{area_label}**:"
                shown_docs = local_docs
            else:
                heading = f"No {matched_spec or 'matching'} doctor directly in **{area_label}**—showing nearest Mumbai specialists:"
                shown_docs = spec_docs[:4]
        else:
            heading = f"Here are our available **{matched_spec or 'Mumbai'}** doctors:"
            shown_docs = spec_docs[:5]

        if matched_spec or area_label:
            doc_lines = "\n".join(
                f"• **{d['name']}** ({d['specialty']}, {d['area']}) — ₹{d['fee']} | {d['location']}"
                for d in shown_docs
            )
            return {
                "reply": f"{heading}\n\n{doc_lines}\n\nClick the button below to reserve a slot.",
                "detected_symptoms": context_symptoms,
                "recommended_specialty": matched_spec or shown_docs[0]["specialty"],
                "quick_replies": ["Start Over"],
            }

        specialties = sorted(all_specs)
        return {
            "reply": (
                f"We have **{len(doctors)} Mumbai doctors** across {len(specialties)} specialties "
                f"({', '.join(specialties)}). Open **Doctors & Booking** or tell me your symptoms!"
            ),
            "detected_symptoms": context_symptoms,
            "quick_replies": ["Fever and cough", "Heartburn & bloating", "Red itchy eyes"],
        }

    # 5. Extract symptoms and merge with conversation context
    new_symptoms = extract_symptoms(text, valid_keys)
    merged = list(dict.fromkeys(context_symptoms + new_symptoms))

    if not merged:
        gemini_reply = _ask_gemini_optional(text, area)
        if gemini_reply:
            return {
                "reply": gemini_reply,
                "detected_symptoms": [],
                "ai_mode": "gemini",
                "quick_replies": [
                    "High fever & body ache",
                    "Throbbing headache & nausea",
                    "Show available doctors",
                ],
            }
        return {
            "reply": (
                "I didn't catch a specific symptom from that. Could you describe what bothers you most? "
                "For example: *headache, fever, cough, stomach pain, skin rash, burning urination, or red eyes*."
            ),
            "detected_symptoms": [],
            "quick_replies": [
                "High fever & body ache",
                "Runny nose & sore throat",
                "Burning urination",
                "Red watery eyes",
            ],
        }

    # 6. Ask a smart follow-up if only 1 symptom so far (unless user asks to check now)
    if len(merged) == 1 and "check now" not in lower:
        s0 = merged[0]
        label0 = s0.replace("_", " ").title()
        hints = FOLLOWUP_HINTS.get(s0, ["low_fever", "fatigue", "nausea", "headache"])
        hint_labels = [h.replace("_", " ").title() for h in hints[:3]]
        return {
            "reply": (
                f"Got it—you mentioned **{label0}**. To narrow this down accurately, are you also experiencing any of these?\n"
                f"• {', '.join(hint_labels)}\n\n"
                "*(Click a quick option below or type any extra symptoms.)*"
            ),
            "detected_symptoms": merged,
            "quick_replies": hint_labels + ["Just this symptom — check now"],
        }

    # 7. Run ML prediction on >= 2 symptoms (or user explicitly says check now)
    prediction = predict_fn(merged)
    top = prediction["top_predictions"][0]
    sym_names = ", ".join(s.replace("_", " ").title() for s in merged)
    precautions = "\n".join(f"• {p}" for p in prediction["precautions"][:2])

    return {
        "reply": (
            f"Based on your symptoms (**{sym_names}**):\n\n"
            f"Top Match: {top['condition']} ({top['confidence']}% confidence)\n"
            f"⚡ **Urgency:** {prediction['urgency']} | **Recommended Specialist:** {prediction['recommended_specialty']}\n\n"
            f"**Safe Precautions:**\n{precautions}\n\n"
            "*Note: This is an educational triage assistant, not a medical diagnosis.*"
        ),
        "detected_symptoms": merged,
        "recommended_specialty": prediction["recommended_specialty"],
        "predicted_condition": top["condition"],
        "urgency": prediction["urgency"],
        "quick_replies": [
            f"Show {prediction['recommended_specialty']}",
            "Start Over",
        ],
    }
