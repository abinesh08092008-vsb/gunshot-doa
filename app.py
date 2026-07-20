"""
app.py
------
Flask backend for the Microphone Array-Based Direction of Arrival (DOA)
Gunshot Detection mini project.

Run with:
    python app.py

Then open http://127.0.0.1:5000 in your browser.
"""

import random

from flask import Flask, jsonify, render_template, request

import database
import doa_engine

app = Flask(__name__)

# Initialize the SQLite database (creates the file/table on first run)
database.init_db()


@app.route("/")
def index():
    return render_template(
        "index.html",
        mic_positions=doa_engine.MIC_POSITIONS.tolist(),
    )


@app.route("/api/simulate", methods=["POST"])
def simulate():
    payload = request.get_json(silent=True) or {}

    angle = payload.get("angle")
    if angle is None or payload.get("random_angle"):
        angle = round(random.uniform(0, 359), 1)

    try:
        angle = float(angle) % 360.0
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid angle value."}), 400

    distance_m = float(payload.get("distance_m", 50.0))
    snr_db = float(payload.get("snr_db", 15.0))

    # Clamp inputs to sane physical/demo ranges
    distance_m = max(1.0, min(distance_m, 2000.0))
    snr_db = max(-5.0, min(snr_db, 40.0))

    result = doa_engine.run_full_pipeline(
        angle_deg=angle, distance_m=distance_m, snr_db=snr_db
    )

    record_id = database.insert_detection(result)
    result["id"] = record_id

    return jsonify(result)


@app.route("/api/history", methods=["GET"])
def history():
    limit = request.args.get("limit", default=50, type=int)
    return jsonify(database.get_history(limit=limit))


@app.route("/api/stats", methods=["GET"])
def stats():
    return jsonify(database.get_stats())


@app.route("/api/clear", methods=["POST"])
def clear():
    database.clear_history()
    return jsonify({"status": "cleared"})


@app.route("/api/array-geometry", methods=["GET"])
def array_geometry():
    return jsonify({
        "mic_positions": doa_engine.MIC_POSITIONS.tolist(),
        "spacing_m": doa_engine.ARRAY_SPACING,
    })


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
