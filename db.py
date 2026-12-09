"""Step 2: SQLite database layer for Doctors and Appointments."""

from datetime import datetime
from pathlib import Path
import sqlite3

DB_PATH = Path(__file__).resolve().parent / "medassist.db"

SEED_DOCTORS = [
    ("Dr. Ananya Sharma", "General Physician", "10 yrs", "4.9", 500, "MedAssist Clinic - Room 101", "09:30 AM,11:00 AM,04:00 PM,06:00 PM"),
    ("Dr. Rohan Kulkarni", "General Physician", "7 yrs", "4.7", 450, "MedAssist Clinic - Room 102", "10:00 AM,12:30 PM,05:00 PM,07:00 PM"),
    ("Dr. Meera Deshmukh", "Neurologist", "12 yrs", "4.9", 900, "Neuro Care Wing - Room 204", "10:30 AM,02:00 PM,05:30 PM"),
    ("Dr. Vikram Nair", "Gastroenterologist", "11 yrs", "4.8", 800, "Digestive Health - Room 208", "09:30 AM,01:00 PM,04:30 PM"),
    ("Dr. Priya Iyer", "ENT Specialist", "8 yrs", "4.8", 650, "ENT Center - Room 106", "11:00 AM,03:00 PM,06:30 PM"),
    ("Dr. Kabir Mehta", "Dermatologist", "9 yrs", "4.9", 700, "Skin & Allergy - Room 109", "10:00 AM,01:30 PM,05:00 PM"),
    ("Dr. Neha Verma", "Pulmonologist", "14 yrs", "4.9", 950, "Respiratory Care - Room 302", "09:00 AM,12:00 PM,04:00 PM"),
    ("Dr. Arjun Rao", "Urologist", "10 yrs", "4.7", 850, "Urology Wing - Room 212", "11:30 AM,03:30 PM,06:00 PM"),
    ("Dr. Sneha Joshi", "Ophthalmologist", "9 yrs", "4.8", 600, "Vision Care - Room 105", "10:00 AM,02:30 PM,05:30 PM"),
]


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create tables and seed doctors if empty."""
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS doctors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                specialty TEXT NOT NULL,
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
                FOREIGN KEY (doctor_id) REFERENCES doctors(id)
            )
            """
        )
        count = conn.execute("SELECT COUNT(*) FROM doctors").fetchone()[0]
        if count == 0:
            conn.executemany(
                """
                INSERT INTO doctors (name, specialty, experience, rating, fee, location, slots)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                SEED_DOCTORS,
            )
        conn.commit()


def get_doctors(specialty: str | None = None) -> list[dict]:
    """Return all doctors, optionally filtered by specialty."""
    with get_connection() as conn:
        if specialty and specialty.lower() != "all":
            rows = conn.execute(
                "SELECT * FROM doctors WHERE LOWER(specialty) = LOWER(?) ORDER BY id",
                (specialty,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM doctors ORDER BY id").fetchall()
    return [dict(r) | {"slots_list": r["slots"].split(",")} for r in rows]


def create_appointment(data: dict) -> dict:
    """Insert a new appointment and return the saved record with doctor details."""
    with get_connection() as conn:
        next_num = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM appointments").fetchone()[0]
        ticket_code = f"MED-2026-{1000 + next_num}"
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

        cur = conn.execute(
            """
            INSERT INTO appointments (
                ticket_code, patient_name, patient_age, patient_phone,
                doctor_id, appointment_date, appointment_slot,
                symptoms_summary, predicted_condition, urgency_level, notes,
                status, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Confirmed', ?)
            """,
            (
                ticket_code,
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
            SELECT a.*, d.name AS doctor_name, d.specialty, d.location, d.fee
            FROM appointments a
            JOIN doctors d ON a.doctor_id = d.id
            WHERE a.id = ?
            """,
            (appt_id,),
        ).fetchone()
    return dict(row)


def get_appointments() -> list[dict]:
    """List all booked appointments newest first."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT a.*, d.name AS doctor_name, d.specialty, d.location, d.fee
            FROM appointments a
            JOIN doctors d ON a.doctor_id = d.id
            ORDER BY a.id DESC
            """
        ).fetchall()
    return [dict(r) for r in rows]


def cancel_appointment(ticket_code: str) -> bool:
    """Mark an appointment as Cancelled."""
    with get_connection() as conn:
        cur = conn.execute(
            "UPDATE appointments SET status = 'Cancelled' WHERE ticket_code = ?",
            (ticket_code,),
        )
        conn.commit()
        return cur.rowcount > 0


if __name__ == "__main__":
    init_db()
    docs = get_doctors()
    print(f"Database initialized at {DB_PATH}")
    print(f"Seeded {len(docs)} doctors across {len({d['specialty'] for d in docs})} specialties.")
