"""
doa_engine.py
-------------
Simulates a small microphone array picking up an impulsive, gunshot-like
sound and estimates the Direction of Arrival (DOA) of that sound using:

    1. Synthetic signal generation (plane-wave propagation model)
    2. Onset / impulsive-event detection (short-time energy)
    3. Time-Delay-of-Arrival (TDOA) estimation via GCC-PHAT
    4. Least-squares DOA estimation from multiple mic-pair TDOAs

No external hardware or real audio is required -- everything is generated
mathematically, which makes the project fully runnable on any machine
while still demonstrating the real signal-processing pipeline used in
actual acoustic gunshot-detection systems (e.g. ShotSpotter-style arrays).

Only numpy is required (a "basic" numeric library, no heavy frameworks).
"""

import numpy as np

SPEED_OF_SOUND = 343.0  # m/s, at ~20 C

# ---------------------------------------------------------------------
# Microphone array geometry: 4 mics arranged in a square, 0.6 m apart,
# centered on the origin. This is a typical small-aperture array used
# for direction (not full localization) finding.
# ---------------------------------------------------------------------
ARRAY_SPACING = 0.6
MIC_POSITIONS = np.array([
    [ ARRAY_SPACING / 2,  ARRAY_SPACING / 2],   # Mic 0: North-East
    [-ARRAY_SPACING / 2,  ARRAY_SPACING / 2],   # Mic 1: North-West
    [-ARRAY_SPACING / 2, -ARRAY_SPACING / 2],   # Mic 2: South-West
    [ ARRAY_SPACING / 2, -ARRAY_SPACING / 2],   # Mic 3: South-East
])
NUM_MICS = MIC_POSITIONS.shape[0]


def _gunshot_pulse(fs, duration=0.05):
    """
    Generate a single-channel synthetic gunshot waveform.

    A real gunshot has a very sharp pressure-wave onset (muzzle blast)
    followed by fast-decaying broadband noise. We approximate this with
    a short burst of white noise shaped by a fast-attack / slow-decay
    envelope, which is a common simplified model for impulsive acoustic
    events in DSP coursework.
    """
    n = int(fs * duration)
    t = np.arange(n) / fs

    # Fast attack (~1 ms), exponential decay envelope (~15 ms tau)
    attack_samples = max(1, int(0.001 * fs))
    envelope = np.ones(n)
    envelope[:attack_samples] = np.linspace(0, 1, attack_samples)
    decay = np.exp(-t / 0.015)
    envelope = envelope * decay

    broadband_noise = np.random.randn(n)
    pulse = broadband_noise * envelope
    pulse = pulse / (np.max(np.abs(pulse)) + 1e-9)
    return pulse


def simulate_array_signals(angle_deg, distance_m=50.0, snr_db=15.0,
                            fs=48000, duration=0.05, pre_pad=0.01):
    """
    Simulate what each of the 4 microphones "hears" for a gunshot fired
    from a given angle (0 deg = East / +x axis, measured counter-clockwise)
    at a given distance.

    Far-field plane-wave assumption is used (valid since the array
    aperture << source distance), i.e. each mic sees a pure time-shifted
    copy of the source signal plus independent sensor noise.

    Returns
    -------
    signals : ndarray, shape (NUM_MICS, N)
    true_delays : ndarray, shape (NUM_MICS,)  seconds, delay relative to
                  the array centroid (can be negative)
    """
    theta = np.deg2rad(angle_deg)
    direction = np.array([np.cos(theta), np.sin(theta)])  # unit vector

    # Under the far-field/plane-wave model, the extra path length for a
    # mic at position p, relative to the array centroid (origin), is
    # -p . direction (mic closer to the source receives the wave sooner)
    path_diff = -(MIC_POSITIONS @ direction)          # meters
    true_delays = path_diff / SPEED_OF_SOUND           # seconds

    source_pulse = _gunshot_pulse(fs, duration)
    pre_pad_samples = int(pre_pad * fs)
    max_extra_delay_samples = int(np.ceil(np.max(np.abs(true_delays)) * fs)) + 2
    total_len = pre_pad_samples + len(source_pulse) + 2 * max_extra_delay_samples

    signals = np.zeros((NUM_MICS, total_len))
    signal_power = np.mean(source_pulse ** 2)
    noise_power = signal_power / (10 ** (snr_db / 10.0))
    noise_std = np.sqrt(noise_power)

    for m in range(NUM_MICS):
        delay_samples = true_delays[m] * fs
        start = pre_pad_samples + max_extra_delay_samples + int(round(delay_samples))
        end = start + len(source_pulse)
        signals[m, start:end] += source_pulse
        signals[m] += np.random.randn(total_len) * noise_std

    return signals, true_delays, fs


def detect_impulsive_event(signals, fs, frame_ms=2.0, threshold_factor=6.0):
    """
    Very simple onset detector: compute short-time energy on the
    reference channel (mic 0), flag a detection if any frame's energy
    exceeds `threshold_factor` times the median frame energy (robust to
    the noise floor). Returns (detected: bool, confidence: float 0-1).
    """
    ref = signals[0]
    frame_len = max(1, int(fs * frame_ms / 1000.0))
    n_frames = len(ref) // frame_len
    if n_frames == 0:
        return False, 0.0

    energies = np.array([
        np.mean(ref[i * frame_len:(i + 1) * frame_len] ** 2)
        for i in range(n_frames)
    ])
    median_energy = np.median(energies) + 1e-12
    peak_ratio = np.max(energies) / median_energy

    detected = peak_ratio > threshold_factor
    # Squash the ratio into a 0-1 "confidence" score for display purposes
    confidence = float(1.0 - np.exp(-(peak_ratio - threshold_factor) / threshold_factor)) \
        if detected else float(peak_ratio / threshold_factor)
    confidence = max(0.0, min(1.0, confidence))
    return detected, confidence


def gcc_phat(sig, refsig, fs, max_tau=None, interp=8):
    """
    Generalized Cross-Correlation with Phase Transform (GCC-PHAT).

    Standard, widely-used method to estimate the time delay between two
    signals that is robust to noise and reverberation, compared to plain
    cross-correlation.

    Returns the estimated delay (seconds) of `sig` relative to `refsig`.
    """
    n = sig.shape[0] + refsig.shape[0]
    SIG = np.fft.rfft(sig, n=n)
    REFSIG = np.fft.rfft(refsig, n=n)
    R = SIG * np.conj(REFSIG)

    denom = np.abs(R)
    denom[denom < 1e-12] = 1e-12
    cc = np.fft.irfft(R / denom, n=(interp * n))

    max_shift = int(interp * n / 2)
    if max_tau:
        max_shift = min(int(interp * fs * max_tau), max_shift)

    cc = np.concatenate((cc[-max_shift:], cc[:max_shift + 1]))

    shift = np.argmax(np.abs(cc)) - max_shift
    tau = shift / float(interp * fs)
    return tau


def estimate_doa(signals, fs):
    """
    Estimate the Direction of Arrival given the multi-channel signals.

    Steps:
      1. Use GCC-PHAT to estimate the TDOA between mic 0 (reference) and
         every other mic.
      2. Each TDOA constrains the source direction to lie on a hyperbola;
         for a compact array we linearize this into:
             (p_i - p_ref) . direction = -SPEED_OF_SOUND * tdoa_i
         which gives one linear equation per mic pair.
      3. Solve the resulting linear system for the unit direction vector
         via least squares, then convert to an angle in degrees.
    """
    max_aperture = np.max(np.linalg.norm(MIC_POSITIONS - MIC_POSITIONS[0], axis=1))
    max_tau = (max_aperture / SPEED_OF_SOUND) * 1.5

    A = []
    b = []
    for m in range(1, NUM_MICS):
        tdoa = gcc_phat(signals[m], signals[0], fs, max_tau=max_tau)
        delta_p = MIC_POSITIONS[m] - MIC_POSITIONS[0]
        A.append(delta_p)
        b.append(-SPEED_OF_SOUND * tdoa)

    A = np.array(A)
    b = np.array(b)

    direction, *_ = np.linalg.lstsq(A, b, rcond=None)
    norm = np.linalg.norm(direction)
    if norm > 1e-9:
        direction = direction / norm

    angle_rad = np.arctan2(direction[1], direction[0])
    angle_deg = (np.rad2deg(angle_rad) + 360.0) % 360.0
    return angle_deg


def run_full_pipeline(angle_deg, distance_m=50.0, snr_db=15.0, fs=48000):
    """
    Convenience wrapper used by the Flask API: simulates the array,
    runs detection + DOA estimation, and returns a result dict.
    """
    signals, true_delays, fs = simulate_array_signals(
        angle_deg=angle_deg, distance_m=distance_m, snr_db=snr_db, fs=fs
    )

    detected, confidence = detect_impulsive_event(signals, fs)

    if detected:
        estimated_angle = estimate_doa(signals, fs)
        diff = (estimated_angle - angle_deg + 180.0) % 360.0 - 180.0
        error_deg = abs(diff)
    else:
        estimated_angle = None
        error_deg = None

    # Downsample the reference channel waveform for lightweight plotting
    ref_wave = signals[0]
    plot_points = 300
    if len(ref_wave) > plot_points:
        idx = np.linspace(0, len(ref_wave) - 1, plot_points).astype(int)
        waveform_preview = ref_wave[idx].tolist()
    else:
        waveform_preview = ref_wave.tolist()

    return {
        "detected": bool(detected),
        "confidence": round(confidence, 3),
        "actual_angle": round(float(angle_deg), 2),
        "estimated_angle": round(float(estimated_angle), 2) if estimated_angle is not None else None,
        "error_deg": round(float(error_deg), 2) if error_deg is not None else None,
        "distance_m": distance_m,
        "snr_db": snr_db,
        "waveform_preview": waveform_preview,
    }
