# Acoustic DOA Console — Microphone Array-Based Direction of Arrival for Gunshot Detection

A self-contained full-stack mini project that simulates a **4-microphone array**
detecting an impulsive, gunshot-like sound and estimating its **Direction of
Arrival (DOA)** using classic acoustic signal-processing techniques —
no special hardware, microphones, or real audio dataset required.

## What it does

1. **Simulates** a small square microphone array (4 mics, 0.6 m spacing).
2. **Generates** a synthetic gunshot-like acoustic impulse (sharp attack,
   fast exponential decay, broadband noise) and propagates it to each mic
   according to a chosen bearing, distance, and signal-to-noise ratio,
   using a far-field plane-wave propagation model.
3. **Detects** the impulsive event using short-time energy analysis
   (onset detection).
4. **Estimates the TDOA** (Time Delay of Arrival) between microphone
   pairs using **GCC-PHAT** (Generalized Cross-Correlation with Phase
   Transform) — the same class of algorithm used in real acoustic
   direction-finding and gunshot-detection systems.
5. **Solves for the direction** of the source using a least-squares fit
   over the mic-pair TDOAs, and reports the estimated bearing, the error
   against the "true" simulated bearing, and a confidence score.
6. **Logs every event to a SQLite database** and displays a live
   dashboard: a radar-style direction "scope", the raw waveform, running
   session statistics, and an event history table.

This lets you demonstrate and defend the full acoustic DOA pipeline
(propagation model → detection → TDOA estimation → direction solving)
without needing an actual microphone array or firearm audio dataset,
which makes it ideal for a BE mini project / academic submission.

## Tech stack

| Layer      | Technology                                  |
|------------|----------------------------------------------|
| Backend    | Python, Flask                                |
| Signal DSP | NumPy (FFT-based GCC-PHAT, least squares)     |
| Database   | SQLite (Python's inbuilt `sqlite3` module)   |
| Frontend   | HTML, CSS, vanilla JavaScript (SVG rendering)|

No React/heavy JS frameworks, no external DSP libraries (like `scipy` or
`librosa`), and no cloud services — everything runs locally with a
minimal dependency footprint.

## Project structure

```
gunshot_doa/
├── app.py                # Flask app & API routes
├── doa_engine.py          # Array simulation + GCC-PHAT + DOA estimation
├── database.py            # SQLite helper (init, insert, history, stats)
├── requirements.txt
├── templates/
│   └── index.html         # Dashboard page
└── static/
    ├── css/style.css       # Console-styled dashboard UI
    └── js/main.js          # Radar scope, waveform plot, API calls
```

## Setup (VS Code / local machine)

1. **Clone or download** this project folder.

2. **Create a virtual environment** (recommended):
   ```bash
   python -m venv venv
   ```
   Activate it:
   - Windows: `venv\Scripts\activate`
   - macOS/Linux: `source venv/bin/activate`

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Run the app:**
   ```bash
   python app.py
   ```

5. **Open the dashboard:**
   Visit [http://127.0.0.1:5000](http://127.0.0.1:5000) in your browser.

The SQLite database file `gunshot_doa.db` is created automatically in
the project folder on first run.

## Using the dashboard

- Set a **bearing** (or leave "Randomize bearing" checked), a source
  **distance**, and a **signal-to-noise ratio**, then click
  **"Fire Simulated Shot"**.
- The scope shows the **actual** bearing (amber, solid) vs the
  **estimated** bearing (cyan, dashed) computed by the DOA pipeline.
- The waveform panel shows the raw signal received at the reference
  microphone (mic 0), including the noise floor and the impulsive
  event.
- The stats panel and event log track every simulated detection,
  persisted in the SQLite database across app restarts.
- Try lowering the SNR slider toward 0 dB or below — the onset
  detector will start missing events, illustrating the real-world
  trade-off between detection sensitivity and false alarms.

## How the DOA math works (short version)

- Mics are placed at known coordinates on a small array (far smaller
  than the source distance), so incoming sound is modeled as a **plane
  wave**: every mic sees the same waveform, only time-shifted.
- For an assumed source bearing `θ`, the extra delay at mic `i`
  (relative to the array center) is `-(mic_position_i · direction(θ)) / c`,
  where `c` is the speed of sound (343 m/s).
- To *estimate* the bearing from received signals, GCC-PHAT computes the
  time delay between each mic and a reference mic by correlating their
  phase spectra (robust to noise/reverberation).
- Each pairwise delay gives one linear constraint on the unknown unit
  direction vector; stacking all mic pairs gives an over-determined
  linear system, solved via least squares (`numpy.linalg.lstsq`) to get
  the best-fit direction, converted back to a bearing in degrees.

## Notes for extending the project

- Swap the synthetic gunshot pulse generator in `doa_engine.py` for a
  real recorded gunshot `.wav` clip if you have access to a licensed
  dataset, and feed it through the same array-simulation pipeline.
- Add a 3rd dimension (elevation) by using a non-planar mic array and
  extending the least-squares system to 3D direction vectors.
- Replace the single onset threshold with a trained classifier (e.g. an
  SVM or small CNN on spectrogram features) to distinguish real
  gunshots from other impulsive sounds (fireworks, car backfires).
- Deploy the Flask app to a service like Render (as with other mini
  projects) if you'd like a hosted demo link alongside the GitHub repo.

## Pushing to GitHub

```bash
git init
git add .
git commit -m "Initial commit: Acoustic DOA console for gunshot detection"
git branch -M main
git remote add origin https://github.com/<your-username>/<your-repo>.git
git push -u origin main
```

## Disclaimer

This is an academic simulation project intended to demonstrate acoustic
signal-processing and direction-finding concepts. It does not detect
real gunfire and is not a substitute for a certified detection system.
