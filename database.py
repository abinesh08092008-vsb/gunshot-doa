"""
database.py
------------
Thin SQLite wrapper for storing gunshot-detection events.
Uses Python's inbuilt sqlite3 module -- no external DB server required.
"""

import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gunshot_doa.db")


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS detections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            detected INTEGER NOT NULL,
            confidence REAL,
            actual_angle REAL,
            estimated_angle REAL,
            error_deg REAL,
            distance_m REAL,
            snr_db REAL
        )
    """)
    conn.commit()
    conn.close()


def insert_detection(result: dict):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO detections
            (timestamp, detected, confidence, actual_angle, estimated_angle,
             error_deg, distance_m, snr_db)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        datetime.utcnow().isoformat(timespec="seconds") + "Z",
        int(result["detected"]),
        result["confidence"],
        result["actual_angle"],
        result["estimated_angle"],
        result["error_deg"],
        result["distance_m"],
        result["snr_db"],
    ))
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return new_id


def get_history(limit=50):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT * FROM detections
        ORDER BY id DESC
        LIMIT ?
    """, (limit,))
    rows = [dict(row) for row in cur.fetchall()]
    conn.close()
    return rows


def get_stats():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) as total FROM detections")
    total = cur.fetchone()["total"]

    cur.execute("SELECT COUNT(*) as hits FROM detections WHERE detected = 1")
    hits = cur.fetchone()["hits"]

    cur.execute("SELECT AVG(error_deg) as avg_err FROM detections WHERE error_deg IS NOT NULL")
    avg_err = cur.fetchone()["avg_err"]

    cur.execute("SELECT AVG(confidence) as avg_conf FROM detections")
    avg_conf = cur.fetchone()["avg_conf"]

    conn.close()
    return {
        "total_events": total,
        "detected_events": hits,
        "avg_error_deg": round(avg_err, 2) if avg_err is not None else None,
        "avg_confidence": round(avg_conf, 3) if avg_conf is not None else None,
    }


def clear_history():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM detections")
    conn.commit()
    conn.close()
