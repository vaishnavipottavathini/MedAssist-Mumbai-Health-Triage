"""SQLite database layer for Patients, Mumbai Doctors, and Appointments."""

from datetime import datetime
from pathlib import Path
import sqlite3
from werkzeug.security import check_password_hash, generate_password_hash

DB_PATH = Path(__file__).resolve().parent / "medassist.db"

MUMBAI_AREAS = [
    "Worli",
    "Lower Parel",
    "Dadar",
    "Bandra",
    "Andheri",
    "Powai",
    "Colaba",
]

# (name, specialty, area, experience, rating, fee, location, slots)
SEED_DOCTORS = [
    # Worli
    ("Dr. Ananya Sharma", "General Physician", "Worli", "10 yrs", "4.9", 600, "Worli Sea Face Clinic, Worli, Mumbai", "09:30 AM,11:00 AM,04:00 PM,06:00 PM"),
    ("Dr. Meera Deshmukh", "Neurologist", "Worli", "12 yrs", "4.9", 1000, "Dr. Annie Besant Rd Neuro Care, Worli, Mumbai", "10:30 AM,02:00 PM,05:30 PM"),
    ("Dr. Kabir Mehta", "Dermatologist", "Worli", "9 yrs", "4.8", 750, "Worli Naka Skin & Allergy Clinic, Worli, Mumbai", "10:00 AM,01:30 PM,05:00 PM"),
    ("Dr. Neha Verma", "Pulmonologist", "Worli", "14 yrs", "4.9", 950, "Prabhadevi-Worli Chest Center, Worli, Mumbai", "09:00 AM,12:00 PM,04:00 PM"),
    ("Dr. Priya Iyer", "ENT Specialist", "Worli", "8 yrs", "4.8", 700, "Atria Mall MedHub, Worli, Mumbai", "11:00 AM,03:00 PM,06:30 PM"),
    # Lower Parel
    ("Dr. Rohan Kulkarni", "General Physician", "Lower Parel", "8 yrs", "4.8", 550, "Kamala Mills Health Clinic, Lower Parel, Mumbai", "10:00 AM,12:30 PM,05:00 PM,07:00 PM"),
    ("Dr. Vikram Nair", "Gastroenterologist", "Lower Parel", "11 yrs", "4.9", 900, "Peninsula Corporate Park Clinic, Lower Parel, Mumbai", "09:30 AM,01:00 PM,04:30 PM"),
    ("Dr. Arjun Rao", "Urologist", "Lower Parel", "10 yrs", "4.7", 850, "Senapati Bapat Marg Urology Center, Lower Parel, Mumbai", "11:30 AM,03:30 PM,06:00 PM"),
    ("Dr. Sneha Joshi", "Ophthalmologist", "Lower Parel", "9 yrs", "4.8", 650, "High Street Eye Care, Lower Parel, Mumbai", "10:00 AM,02:30 PM,05:30 PM"),
    ("Dr. Ritu Kapoor", "Dermatologist", "Lower Parel", "7 yrs", "4.7", 700, "Phoenix Care Polyclinic, Lower Parel, Mumbai", "11:00 AM,04:00 PM,06:30 PM"),
    # Dadar
    ("Dr. Siddharth Patwardhan", "General Physician", "Dadar", "13 yrs", "4.9", 500, "Shivaji Park Family Clinic, Dadar West, Mumbai", "09:00 AM,11:30 AM,05:00 PM"),
    ("Dr. Kavita Gokhale", "ENT Specialist", "Dadar", "10 yrs", "4.8", 650, "Dadar TT ENT & Voice Clinic, Dadar, Mumbai", "10:30 AM,02:00 PM,06:00 PM"),
    ("Dr. Nikhil Sawant", "Neurologist", "Dadar", "11 yrs", "4.8", 950, "Hinduja Road Brain & Spine, Dadar, Mumbai", "11:00 AM,03:30 PM,06:30 PM"),
    # Bandra
    ("Dr. Ayesha Khan", "General Physician", "Bandra", "9 yrs", "4.9", 650, "Pali Hill Medical Center, Bandra West, Mumbai", "09:30 AM,12:00 PM,05:30 PM"),
    ("Dr. Sameer Merchant", "Gastroenterologist", "Bandra", "12 yrs", "4.8", 950, "Linking Road Digestive Care, Bandra West, Mumbai", "10:00 AM,01:30 PM,04:30 PM"),
    ("Dr. Tara D'Souza", "Ophthalmologist", "Bandra", "10 yrs", "4.9", 700, "Hill Road Vision Clinic, Bandra West, Mumbai", "10:30 AM,03:00 PM,05:30 PM"),
    # Andheri
    ("Dr. Vivek Shetty", "General Physician", "Andheri", "11 yrs", "4.8", 550, "Lokhandwala Care Clinic, Andheri West, Mumbai", "09:30 AM,12:30 PM,06:00 PM"),
    ("Dr. Pooja Chavan", "Pulmonologist", "Andheri", "9 yrs", "4.7", 850, "Veera Desai Respiratory Clinic, Andheri West, Mumbai", "10:00 AM,02:00 PM,05:00 PM"),
    # Powai
    ("Dr. Aditya Menon", "General Physician", "Powai", "10 yrs", "4.9", 600, "Hiranandani Gardens Polyclinic, Powai, Mumbai", "09:00 AM,11:30 AM,04:30 PM"),
    ("Dr. Shalini Hegde", "Dermatologist", "Powai", "8 yrs", "4.8", 750, "Lakeview Skin Clinic, Powai, Mumbai", "11:00 AM,03:00 PM,06:00 PM"),
    # Colaba
    ("Dr. Farhan Contractor", "General Physician", "Colaba", "15 yrs", "4.9", 650, "Colaba Causeway Medical Hub, Colaba, Mumbai", "09:30 AM,01:00 PM,05:00 PM"),
    ("Dr. Nandini Parekh", "Urologist", "Colaba", "12 yrs", "4.8", 900, "Cuffe Parade Health Center, Colaba, Mumbai", "10:30 AM,03:30 PM,06:00 PM"),
]


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _table_columns(conn: sqlite3.Connection, table_name: str) -> set[str]:
    rows = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
    return {r["name"] for r in rows}


def init_db() -> None:
    """Create/upgrade tables and seed Mumbai doctors + demo patient."""
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS patients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_id TEXT UNIQUE NOT NULL,
                full_name TEXT NOT NULL,
                age INTEGER NOT NULL,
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
                area TEXT NOT NULL DEFAULT 'Worli',
                experience TEXT NOT NULL,
                rating TEXT NOT NULL,
                fee INTEGER NOT NULL,
                location TEXT NOT NULL,
                slots TEXT NOT NULL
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

        # Safe schema upgrades if medassist.db existed from earlier version
        doc_cols = _table_columns(conn, "doctors")
        if "area" not in doc_cols:
            conn.execute("ALTER TABLE doctors ADD COLUMN area TEXT NOT NULL DEFAULT ''")
            # Refresh old non-Mumbai seed rows with Mumbai area-wise doctors
            appt_count = conn.execute("SELECT COUNT(*) FROM appointments").fetchone()[0]
            if appt_count == 0:
                conn.execute("DELETE FROM doctors")

        appt_cols = _table_columns(conn, "appointments")
        if "patient_user_id" not in appt_cols:
            conn.execute("ALTER TABLE appointments ADD COLUMN patient_user_id INTEGER")

        if conn.execute("SELECT COUNT(*) FROM doctors").fetchone()[0] == 0:
            conn.executemany(
                """
                INSERT INTO doctors (name, specialty, area, experience, rating, fee, location, slots)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                SEED_DOCTORS,
            )

        # Seed demo patient if patients table is empty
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


def _sanitize_patient(row: sqlite3.Row | None) -> dict | None:
    if not row:
        return None
    d = dict(row)
    d.pop("password_hash", None)
    return d


def register_patient(data: dict) -> tuple[dict | None, str | None]:
    """Register a new patient account and return (patient_dict, error_message)."""
    email = data["email"].strip().lower()
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT id FROM patients WHERE LOWER(email) = ?", (email,)
        ).fetchone()
        if existing:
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


def authenticate_patient(identifier: str, password: str) -> dict | None:
    """Authenticate a patient by Patient ID (PAT-1001) or Email + password."""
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


def get_doctors(
    specialty: str | None = None,
    area: str | None = None,
    include_nearby: bool = False,
) -> dict:
    """Return doctors filtered by specialty and Mumbai area, with fallback to nearby Mumbai areas."""
    with get_connection() as conn:
        query = "SELECT * FROM doctors WHERE 1=1"
        params: list = []
        if specialty and specialty.lower() != "all":
            query += " AND LOWER(specialty) = LOWER(?)"
            params.append(specialty)
        query += " ORDER BY id"
        all_matching = [dict(r) | {"slots_list": r["slots"].split(",")} for r in conn.execute(query, params).fetchall()]

    if not area or area.lower() == "all":
        return {"doctors": all_matching, "exact_area_count": len(all_matching), "fallback_used": False}

    area_lower = area.strip().lower()
    in_area = [d for d in all_matching if d["area"].lower() == area_lower]
    other_areas = [d for d in all_matching if d["area"].lower() != area_lower]

    if in_area and not include_nearby:
        return {"doctors": in_area, "exact_area_count": len(in_area), "fallback_used": False}

    if in_area and include_nearby:
        return {"doctors": in_area + other_areas, "exact_area_count": len(in_area), "fallback_used": False}

    # If no specialist exists in that exact locality, show nearest Mumbai doctors
    return {"doctors": other_areas, "exact_area_count": 0, "fallback_used": True}


def create_appointment(data: dict, patient_user_id: int | None = None) -> dict:
    """Insert a new appointment and return the saved record with doctor details."""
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
            SELECT a.*, d.name AS doctor_name, d.specialty, d.area AS doctor_area, d.location, d.fee
            FROM appointments a
            JOIN doctors d ON a.doctor_id = d.id
            WHERE a.id = ?
            """,
            (appt_id,),
        ).fetchone()
    return dict(row)


def get_appointments(patient_user_id: int | None = None) -> list[dict]:
    """List booked appointments (scoped to logged-in patient when provided)."""
    with get_connection() as conn:
        if patient_user_id is not None:
            rows = conn.execute(
                """
                SELECT a.*, d.name AS doctor_name, d.specialty, d.area AS doctor_area, d.location, d.fee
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
                SELECT a.*, d.name AS doctor_name, d.specialty, d.area AS doctor_area, d.location, d.fee
                FROM appointments a
                JOIN doctors d ON a.doctor_id = d.id
                ORDER BY a.id DESC
                """
            ).fetchall()
    return [dict(r) for r in rows]


def cancel_appointment(ticket_code: str, patient_user_id: int | None = None) -> bool:
    """Mark an appointment as Cancelled (verifying ownership if patient_user_id is provided)."""
    with get_connection() as conn:
        if patient_user_id is not None:
            cur = conn.execute(
                "UPDATE appointments SET status = 'Cancelled' WHERE ticket_code = ? AND patient_user_id = ?",
                (ticket_code, patient_user_id),
            )
        else:
            cur = conn.execute(
                "UPDATE appointments SET status = 'Cancelled' WHERE ticket_code = ?",
                (ticket_code,),
            )
        conn.commit()
        return cur.rowcount > 0


if __name__ == "__main__":
    init_db()
    res = get_doctors()
    print(f"Database initialized at {DB_PATH}")
    print(f"Seeded {len(res['doctors'])} Mumbai doctors across {len(MUMBAI_AREAS)} areas.")
