"""SQLite database layer for Patients, Mumbai Hospitals/Doctors, Triage Records, Vitals, and Appointments."""

from datetime import datetime
import math
from pathlib import Path
import sqlite3
from werkzeug.security import check_password_hash, generate_password_hash

DB_PATH = Path(__file__).resolve().parent / "medassist.db"

MUMBAI_LOCATIONS = [
    {"area": "Andheri West", "pincode": "400053", "clinics_nearby": 14, "lat": 19.1364, "lng": 72.8296},
    {"area": "Bandra West", "pincode": "400050", "clinics_nearby": 11, "lat": 19.0596, "lng": 72.8295},
    {"area": "Powai", "pincode": "400076", "clinics_nearby": 8, "lat": 19.1176, "lng": 72.9060},
    {"area": "Dadar", "pincode": "400014", "clinics_nearby": 12, "lat": 19.0178, "lng": 72.8478},
    {"area": "Worli", "pincode": "400018", "clinics_nearby": 9, "lat": 19.0166, "lng": 72.8162},
    {"area": "Lower Parel", "pincode": "400013", "clinics_nearby": 10, "lat": 18.9977, "lng": 72.8376},
    {"area": "Colaba", "pincode": "400005", "clinics_nearby": 6, "lat": 18.9067, "lng": 72.8147},
    {"area": "Borivali West", "pincode": "400092", "clinics_nearby": 15, "lat": 19.2307, "lng": 72.8567},
]

AREA_COORDS = {loc["area"]: (loc["lat"], loc["lng"]) for loc in MUMBAI_LOCATIONS}
MUMBAI_AREAS = [loc["area"] for loc in MUMBAI_LOCATIONS]

# (name, specialty, area, experience, rating, fee, location, slots, hospital_name, distance_km, wait_mins, is_er)
SEED_DOCTORS = [
    # Andheri West (400053)
    ("Dr. Vivek Shetty", "General Physician", "Andheri West", "11 yrs", "4.9", 700, "Four Bungalows, Andheri West, Mumbai", "09:30 AM,11:30 AM,04:00 PM,06:30 PM", "Kokilaben Dhirubhai Ambani Hospital", 1.2, 15, 1),
    ("Dr. Pooja Chavan", "Pulmonologist", "Andheri West", "9 yrs", "4.8", 900, "Juhu Scheme, Andheri West, Mumbai", "10:00 AM,02:00 PM,05:00 PM", "Criticare Asia Multispecialty Hospital", 1.8, 25, 1),
    ("Dr. Aarav Kulkarni", "Gastroenterologist", "Andheri West", "12 yrs", "4.8", 850, "Link Road, Andheri West, Mumbai", "10:30 AM,01:30 PM,05:30 PM", "Andheri Health & Triage Center", 2.1, 10, 0),
    ("Dr. Rhea D'Silva", "Dermatologist", "Andheri West", "8 yrs", "4.9", 750, "Lokhandwala Complex, Andheri West, Mumbai", "11:00 AM,03:00 PM,06:00 PM", "Lokhandwala Skin & Care Clinic", 1.5, 12, 0),
    # Bandra West (400050)
    ("Dr. Ayesha Khan", "General Physician", "Bandra West", "10 yrs", "4.9", 750, "Chapel Road, Bandra West, Mumbai", "09:30 AM,12:00 PM,05:30 PM", "Lilavati Hospital & Research Centre", 1.1, 18, 1),
    ("Dr. Sameer Merchant", "Gastroenterologist", "Bandra West", "13 yrs", "4.8", 950, "Linking Road, Bandra West, Mumbai", "10:00 AM,01:30 PM,04:30 PM", "Holy Family Multispeciality Hospital", 1.6, 20, 1),
    ("Dr. Tara D'Souza", "Ophthalmologist", "Bandra West", "9 yrs", "4.9", 700, "Hill Road, Bandra West, Mumbai", "10:30 AM,03:00 PM,05:30 PM", "Hill Road Vision & Triage Clinic", 0.9, 10, 0),
    # Powai (400076)
    ("Dr. Aditya Menon", "General Physician", "Powai", "11 yrs", "4.9", 700, "Hiranandani Gardens, Powai, Mumbai", "09:00 AM,11:30 AM,04:30 PM", "Dr. L H Hiranandani Hospital", 1.0, 15, 1),
    ("Dr. Shalini Hegde", "Dermatologist", "Powai", "8 yrs", "4.8", 750, "Lakeview Road, Powai, Mumbai", "11:00 AM,03:00 PM,06:00 PM", "Powai Polyclinic & Urgent Care", 1.4, 12, 0),
    ("Dr. Kunal Deshpande", "ENT Specialist", "Powai", "10 yrs", "4.7", 800, "Chandivali Farm Rd, Powai, Mumbai", "10:00 AM,01:00 PM,05:00 PM", "SevenHills Medical Hub, Powai", 2.0, 20, 1),
    # Dadar (400014)
    ("Dr. Siddharth Patwardhan", "General Physician", "Dadar", "13 yrs", "4.9", 600, "Shivaji Park, Dadar West, Mumbai", "09:00 AM,11:30 AM,05:00 PM", "Shushrusha Citizens Hospital, Dadar", 1.1, 14, 1),
    ("Dr. Kavita Gokhale", "ENT Specialist", "Dadar", "10 yrs", "4.8", 650, "Dadar TT Circle, Dadar East, Mumbai", "10:30 AM,02:00 PM,06:00 PM", "Dadar ENT & Care Center", 1.3, 10, 0),
    ("Dr. Nikhil Sawant", "Neurologist", "Dadar", "12 yrs", "4.9", 1000, "Veer Savarkar Marg, Dadar-Mahim, Mumbai", "11:00 AM,03:30 PM,06:30 PM", "P. D. Hinduja National Hospital", 1.7, 22, 1),
    # Worli (400018)
    ("Dr. Ananya Sharma", "General Physician", "Worli", "10 yrs", "4.9", 600, "Worli Sea Face, Worli, Mumbai", "09:30 AM,11:00 AM,04:00 PM,06:00 PM", "Worli Sea Face Health Clinic", 0.8, 10, 0),
    ("Dr. Meera Deshmukh", "Neurologist", "Worli", "12 yrs", "4.9", 1000, "Dr. Annie Besant Rd, Worli, Mumbai", "10:30 AM,02:00 PM,05:30 PM", "Gleneagles / Worli Neuro Care", 1.2, 18, 1),
    ("Dr. Kabir Mehta", "Dermatologist", "Worli", "9 yrs", "4.8", 750, "Worli Naka, Worli, Mumbai", "10:00 AM,01:30 PM,05:00 PM", "Worli Naka Skin & Allergy Clinic", 1.0, 12, 0),
    ("Dr. Neha Verma", "Pulmonologist", "Worli", "14 yrs", "4.9", 950, "Prabhadevi-Worli Link, Worli, Mumbai", "09:00 AM,12:00 PM,04:00 PM", "Prabhadevi-Worli Chest Center", 1.5, 16, 1),
    ("Dr. Priya Iyer", "ENT Specialist", "Worli", "8 yrs", "4.8", 700, "Atria Mall Road, Worli, Mumbai", "11:00 AM,03:00 PM,06:30 PM", "Atria MedHub Clinic, Worli", 1.1, 10, 0),
    # Lower Parel (400013)
    ("Dr. Rohan Kulkarni", "General Physician", "Lower Parel", "8 yrs", "4.8", 550, "Kamala Mills, Lower Parel, Mumbai", "10:00 AM,12:30 PM,05:00 PM,07:00 PM", "Kamala Mills Urgent Care Clinic", 0.7, 10, 0),
    ("Dr. Vikram Nair", "Gastroenterologist", "Lower Parel", "11 yrs", "4.9", 900, "Dr. E Borges Marg, Lower Parel, Mumbai", "09:30 AM,01:00 PM,04:30 PM", "Gleneagles Global Hospital, Parel", 1.3, 20, 1),
    ("Dr. Arjun Rao", "Urologist", "Lower Parel", "10 yrs", "4.7", 850, "Senapati Bapat Marg, Lower Parel, Mumbai", "11:30 AM,03:30 PM,06:00 PM", "Peninsula Urology & Care Center", 1.1, 15, 0),
    ("Dr. Sneha Joshi", "Ophthalmologist", "Lower Parel", "9 yrs", "4.8", 650, "High Street Phoenix, Lower Parel, Mumbai", "10:00 AM,02:30 PM,05:30 PM", "Phoenix Eye & Triage Clinic", 0.9, 12, 0),
    # Colaba (400005)
    ("Dr. Farhan Contractor", "General Physician", "Colaba", "15 yrs", "4.9", 650, "Colaba Causeway, Colaba, Mumbai", "09:30 AM,01:00 PM,05:00 PM", "Colaba Causeway Medical Hub", 0.9, 12, 0),
    ("Dr. Nandini Parekh", "Urologist", "Colaba", "12 yrs", "4.8", 900, "Marine Lines-Colaba Rd, Mumbai", "10:30 AM,03:30 PM,06:00 PM", "Bombay Hospital & Medical Centre", 1.9, 20, 1),
    # Borivali West (400092)
    ("Dr. Pranav Joshi", "General Physician", "Borivali West", "11 yrs", "4.8", 550, "IC Colony, Borivali West, Mumbai", "09:30 AM,12:00 PM,05:30 PM", "Apex Multispeciality Hospital", 1.1, 15, 1),
    ("Dr. Swati Gokhale", "Neurologist", "Borivali West", "10 yrs", "4.8", 900, "Link Road, Borivali West, Mumbai", "10:30 AM,03:00 PM,06:00 PM", "Karuna Hospital & Neuro Centre", 1.6, 18, 1),
]


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create tables for patients, doctors, appointments, triage history, and vitals."""
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS patients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_id TEXT UNIQUE NOT NULL,
                full_name TEXT NOT NULL,
                age INTEGER NOT NULL DEFAULT 25,
                phone TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                area TEXT DEFAULT '',
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS doctors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                specialty TEXT NOT NULL,
                area TEXT NOT NULL DEFAULT 'Andheri West',
                experience TEXT NOT NULL,
                rating TEXT NOT NULL,
                fee INTEGER NOT NULL,
                location TEXT NOT NULL,
                slots TEXT NOT NULL,
                hospital_name TEXT NOT NULL DEFAULT '',
                distance_km REAL NOT NULL DEFAULT 1.5,
                wait_mins INTEGER NOT NULL DEFAULT 15,
                is_er INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS appointments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_code TEXT UNIQUE NOT NULL,
                patient_user_id INTEGER,
                patient_name TEXT NOT NULL,
                patient_age INTEGER NOT NULL,
                patient_phone TEXT NOT NULL,
                doctor_id INTEGER NOT NULL,
                appointment_date TEXT NOT NULL,
                appointment_slot TEXT NOT NULL,
                symptoms_summary TEXT,
                predicted_condition TEXT,
                urgency_level TEXT,
                notes TEXT,
                status TEXT NOT NULL DEFAULT 'Confirmed',
                created_at TEXT NOT NULL,
                FOREIGN KEY (doctor_id) REFERENCES doctors(id),
                FOREIGN KEY (patient_user_id) REFERENCES patients(id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS triage_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_user_id INTEGER NOT NULL,
                area TEXT DEFAULT '',
                symptoms_summary TEXT NOT NULL,
                predicted_condition TEXT NOT NULL,
                confidence REAL NOT NULL,
                urgency TEXT NOT NULL,
                recommended_specialty TEXT NOT NULL,
                severity TEXT DEFAULT 'Moderate',
                duration TEXT DEFAULT '1-3 days',
                created_at TEXT NOT NULL,
                FOREIGN KEY (patient_user_id) REFERENCES patients(id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS patient_vitals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_user_id INTEGER NOT NULL,
                temperature_f TEXT DEFAULT '',
                bp TEXT DEFAULT '',
                heart_rate TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                recorded_at TEXT NOT NULL,
                FOREIGN KEY (patient_user_id) REFERENCES patients(id)
            )
            """
        )

        if conn.execute("SELECT COUNT(*) FROM doctors").fetchone()[0] == 0:
            conn.executemany(
                """
                INSERT INTO doctors (
                    name, specialty, area, experience, rating, fee,
                    location, slots, hospital_name, distance_km, wait_mins, is_er
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                SEED_DOCTORS,
            )

        if conn.execute("SELECT COUNT(*) FROM patients").fetchone()[0] == 0:
            conn.execute(
                """
                INSERT INTO patients (patient_id, full_name, age, phone, email, password_hash, area, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "PAT-1001",
                    "Vaishnavi P.",
                    21,
                    "9876543210",
                    "demo@medassist.in",
                    generate_password_hash("medassist123"),
                    "",
                    datetime.now().strftime("%Y-%m-%d %H:%M"),
                ),
            )
        conn.commit()


def _attach_coords(doc: dict) -> dict:
    """Add deterministic clinic coordinates around its Mumbai neighborhood for Leaflet map pins."""
    base_lat, base_lng = AREA_COORDS.get(doc["area"], (19.0760, 72.8777))
    angle = (doc["id"] * 1.37) % (2 * math.pi)
    radius = 0.004 + (doc["distance_km"] * 0.0035)
    doc["lat"] = round(base_lat + radius * math.sin(angle), 5)
    doc["lng"] = round(base_lng + radius * math.cos(angle), 5)
    doc["slots_list"] = doc["slots"].split(",")
    return doc


def _sanitize_patient(row: sqlite3.Row | None) -> dict | None:
    if not row:
        return None
    d = dict(row)
    d.pop("password_hash", None)
    return d


def register_patient(data: dict) -> tuple[dict | None, str | None]:
    email = data["email"].strip().lower()
    with get_connection() as conn:
        if conn.execute("SELECT id FROM patients WHERE LOWER(email) = ?", (email,)).fetchone():
            return None, "An account with this email already exists. Please sign in."
        next_num = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM patients").fetchone()[0]
        patient_code = f"PAT-{1000 + next_num}"
        cur = conn.execute(
            """
            INSERT INTO patients (patient_id, full_name, age, phone, email, password_hash, area, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                patient_code,
                data["full_name"].strip(),
                int(data["age"]),
                data["phone"].strip(),
                email,
                generate_password_hash(data["password"]),
                data.get("area", ""),
                datetime.now().strftime("%Y-%m-%d %H:%M"),
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM patients WHERE id = ?", (cur.lastrowid,)).fetchone()
    return _sanitize_patient(row), None


def get_or_create_patient_by_phone(phone: str, area: str = "") -> dict:
    clean_phone = "".join(ch for ch in phone if ch.isdigit())[-10:]
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM patients WHERE phone = ? ORDER BY id LIMIT 1",
            (clean_phone,),
        ).fetchone()
        if row:
            return _sanitize_patient(row)
        next_num = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM patients").fetchone()[0]
        patient_code = f"PAT-{1000 + next_num}"
        cur = conn.execute(
            """
            INSERT INTO patients (patient_id, full_name, age, phone, email, password_hash, area, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                patient_code,
                f"Patient {clean_phone[-4:]}",
                25,
                clean_phone,
                f"mobile.{clean_phone}@medassist.in",
                generate_password_hash(f"otp-{clean_phone}"),
                area,
                datetime.now().strftime("%Y-%m-%d %H:%M"),
            ),
        )
        conn.commit()
        new_row = conn.execute("SELECT * FROM patients WHERE id = ?", (cur.lastrowid,)).fetchone()
    return _sanitize_patient(new_row)


def authenticate_patient(identifier: str, password: str) -> dict | None:
    ident = identifier.strip().lower()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM patients WHERE LOWER(patient_id) = ? OR LOWER(email) = ?",
            (ident, ident),
        ).fetchone()
    if not row or not check_password_hash(row["password_hash"], password):
        return None
    return _sanitize_patient(row)


def get_patient_by_id(patient_db_id: int) -> dict | None:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM patients WHERE id = ?", (patient_db_id,)).fetchone()
    return _sanitize_patient(row)


def update_patient_area(patient_db_id: int, area: str) -> None:
    with get_connection() as conn:
        conn.execute("UPDATE patients SET area = ? WHERE id = ?", (area, patient_db_id))
        conn.commit()


def detect_nearest_area(lat: float, lng: float) -> dict:
    return min(MUMBAI_LOCATIONS, key=lambda loc: math.hypot(loc["lat"] - lat, loc["lng"] - lng))


def get_doctors(
    specialty: str | None = None,
    area: str | None = None,
    include_nearby: bool = False,
) -> dict:
    with get_connection() as conn:
        query = "SELECT * FROM doctors WHERE 1=1"
        params: list = []
        if specialty and specialty.lower() != "all":
            query += " AND LOWER(specialty) = LOWER(?)"
            params.append(specialty)
        query += " ORDER BY distance_km, id"
        all_matching = [_attach_coords(dict(r)) for r in conn.execute(query, params).fetchall()]

    if not area or area.lower() == "all":
        return {"doctors": all_matching, "exact_area_count": len(all_matching), "fallback_used": False}

    area_lower = area.strip().lower()
    in_area = [d for d in all_matching if d["area"].lower() == area_lower]
    other_areas = [d for d in all_matching if d["area"].lower() != area_lower]

    if in_area and not include_nearby:
        return {"doctors": in_area, "exact_area_count": len(in_area), "fallback_used": False}
    if in_area and include_nearby:
        return {"doctors": in_area + other_areas, "exact_area_count": len(in_area), "fallback_used": False}

    return {"doctors": other_areas, "exact_area_count": 0, "fallback_used": True}


def create_appointment(data: dict, patient_user_id: int | None = None) -> dict:
    with get_connection() as conn:
        next_num = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM appointments").fetchone()[0]
        ticket_code = f"MED-2026-{1000 + next_num}"
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

        cur = conn.execute(
            """
            INSERT INTO appointments (
                ticket_code, patient_user_id, patient_name, patient_age, patient_phone,
                doctor_id, appointment_date, appointment_slot,
                symptoms_summary, predicted_condition, urgency_level, notes,
                status, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Confirmed', ?)
            """,
            (
                ticket_code,
                patient_user_id,
                data["patient_name"].strip(),
                int(data["patient_age"]),
                data["patient_phone"].strip(),
                int(data["doctor_id"]),
                data["appointment_date"],
                data["appointment_slot"],
                data.get("symptoms_summary", ""),
                data.get("predicted_condition", ""),
                data.get("urgency_level", "Low"),
                data.get("notes", ""),
                now_str,
            ),
        )
        appt_id = cur.lastrowid
        conn.commit()

        row = conn.execute(
            """
            SELECT a.*, d.name AS doctor_name, d.specialty, d.area AS doctor_area,
                   d.location, d.hospital_name, d.fee
            FROM appointments a
            JOIN doctors d ON a.doctor_id = d.id
            WHERE a.id = ?
            """,
            (appt_id,),
        ).fetchone()
    return dict(row)


def get_appointments(patient_user_id: int | None = None) -> list[dict]:
    with get_connection() as conn:
        if patient_user_id is not None:
            rows = conn.execute(
                """
                SELECT a.*, d.name AS doctor_name, d.specialty, d.area AS doctor_area,
                       d.location, d.hospital_name, d.fee
                FROM appointments a
                JOIN doctors d ON a.doctor_id = d.id
                WHERE a.patient_user_id = ?
                ORDER BY a.id DESC
                """,
                (patient_user_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT a.*, d.name AS doctor_name, d.specialty, d.area AS doctor_area,
                       d.location, d.hospital_name, d.fee
                FROM appointments a
                JOIN doctors d ON a.doctor_id = d.id
                ORDER BY a.id DESC
                """
            ).fetchall()
    return [dict(r) for r in rows]


def get_appointment_by_ticket(ticket_code: str) -> dict | None:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT a.*, d.name AS doctor_name, d.specialty, d.area AS doctor_area,
                   d.location, d.hospital_name, d.fee
            FROM appointments a
            JOIN doctors d ON a.doctor_id = d.id
            WHERE a.ticket_code = ?
            """,
            (ticket_code,),
        ).fetchone()
    return dict(row) if row else None


def update_appointment_status(ticket_code: str, status: str, patient_user_id: int | None = None) -> bool:
    with get_connection() as conn:
        if patient_user_id is not None:
            cur = conn.execute(
                "UPDATE appointments SET status = ? WHERE ticket_code = ? AND patient_user_id = ?",
                (status, ticket_code, patient_user_id),
            )
        else:
            cur = conn.execute(
                "UPDATE appointments SET status = ? WHERE ticket_code = ?",
                (status, ticket_code),
            )
        conn.commit()
        return cur.rowcount > 0


def save_triage_record(patient_user_id: int, data: dict) -> dict:
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO triage_records (
                patient_user_id, area, symptoms_summary, predicted_condition,
                confidence, urgency, recommended_specialty, severity, duration, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                patient_user_id,
                data.get("area", ""),
                data["symptoms_summary"],
                data["predicted_condition"],
                float(data.get("confidence", 0)),
                data["urgency"],
                data["recommended_specialty"],
                data.get("severity", "Moderate"),
                data.get("duration", "1-3 days"),
                now_str,
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM triage_records WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(row)


def get_triage_records(patient_user_id: int | None = None) -> list[dict]:
    with get_connection() as conn:
        if patient_user_id is not None:
            rows = conn.execute(
                "SELECT * FROM triage_records WHERE patient_user_id = ? ORDER BY id DESC",
                (patient_user_id,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM triage_records ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


def save_patient_vital(patient_user_id: int, data: dict) -> dict:
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO patient_vitals (patient_user_id, temperature_f, bp, heart_rate, notes, recorded_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                patient_user_id,
                str(data.get("temperature_f", "")).strip(),
                str(data.get("bp", "")).strip(),
                str(data.get("heart_rate", "")).strip(),
                str(data.get("notes", "")).strip(),
                now_str,
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM patient_vitals WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(row)


def get_patient_vitals(patient_user_id: int) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM patient_vitals WHERE patient_user_id = ? ORDER BY id DESC",
            (patient_user_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_admin_analytics() -> dict:
    """Return aggregate appointment & triage stats for the Clinic Admin Dashboard."""
    with get_connection() as conn:
        appts = get_appointments(None)
        triage = get_triage_records(None)
        total_patients = conn.execute("SELECT COUNT(*) FROM patients").fetchone()[0]

    by_area: dict[str, int] = {}
    by_condition: dict[str, int] = {}
    by_urgency: dict[str, int] = {"High": 0, "Medium": 0, "Low": 0}

    for a in appts:
        area = a.get("doctor_area") or "Mumbai"
        by_area[area] = by_area.get(area, 0) + 1
        urg = a.get("urgency_level") or "Low"
        if urg in by_urgency:
            by_urgency[urg] += 1
        cond = a.get("predicted_condition") or "General Consultation"
        by_condition[cond] = by_condition.get(cond, 0) + 1

    for t in triage:
        cond = t.get("predicted_condition")
        if cond:
            by_condition[cond] = by_condition.get(cond, 0) + 1

    return {
        "total_appointments": len(appts),
        "confirmed_count": sum(1 for a in appts if a["status"] == "Confirmed"),
        "completed_count": sum(1 for a in appts if a["status"] == "Completed"),
        "total_triage_assessments": len(triage),
        "total_patients": total_patients,
        "by_area": sorted(by_area.items(), key=lambda x: x[1], reverse=True),
        "by_condition": sorted(by_condition.items(), key=lambda x: x[1], reverse=True)[:6],
        "by_urgency": by_urgency,
        "appointments": appts,
    }


if __name__ == "__main__":
    init_db()
    print(f"Database ready at {DB_PATH}")
