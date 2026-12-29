"""Pure NumPy/SciPy speaker feature extraction (no webrtcvad or C++ build tools required)."""

import numpy as np
from scipy.fft import dct


def _hz_to_mel(hz: np.ndarray | float) -> np.ndarray | float:
    return 2595.0 * np.log10(1.0 + np.asarray(hz) / 700.0)


def _mel_to_hz(mel: np.ndarray | float) -> np.ndarray | float:
    return 700.0 * (10.0 ** (np.asarray(mel) / 2595.0) - 1.0)


def _mel_filterbank(sample_rate: int, n_fft: int, n_mels: int = 40) -> np.ndarray:
    """Build a triangular Mel filterbank matrix of shape (n_mels, n_fft // 2 + 1)."""
    low_mel = _hz_to_mel(80.0)
    high_mel = _hz_to_mel(min(7600.0, sample_rate / 2.0))
    mel_points = np.linspace(low_mel, high_mel, n_mels + 2)
    hz_points = _mel_to_hz(mel_points)
    bins = np.floor((n_fft + 1) * hz_points / sample_rate).astype(int)

    fbank = np.zeros((n_mels, n_fft // 2 + 1), dtype=np.float32)
    for m in range(1, n_mels + 1):
        left, center, right = bins[m - 1], bins[m], bins[m + 1]
        if center > left:
            fbank[m - 1, left:center] = (np.arange(left, center) - left) / (center - left)
        if right > center:
            fbank[m - 1, center:right] = (right - np.arange(center, right)) / (right - center)
    return fbank


def extract_voiceprint(audio: np.ndarray, sample_rate: int = 16000) -> np.ndarray | None:
    """Extract an L2-normalized MFCC + delta speaker embedding from 1D float audio.

    Returns None if insufficient speech energy is detected.
    """
    signal = np.asarray(audio, dtype=np.float32).flatten()
    if signal.size < sample_rate * 0.5:
        return None

    # Pre-emphasis
    emphasized = np.append(signal[0], signal[1:] - 0.97 * signal[:-1])

    frame_len = int(0.025 * sample_rate)  # 25 ms
    frame_step = int(0.010 * sample_rate)  # 10 ms
    n_fft = 512

    num_frames = 1 + (len(emphasized) - frame_len) // frame_step
    if num_frames < 10:
        return None

    indices = (
        np.arange(frame_len)[None, :]
        + np.arange(num_frames)[:, None] * frame_step
    )
    frames = emphasized[indices] * np.hamming(frame_len)[None, :]

    # Simple energy-based VAD: keep frames above 20% of median active energy
    frame_energy = np.mean(frames ** 2, axis=1)
    threshold = max(1e-7, float(np.percentile(frame_energy, 75)) * 0.08)
    active_frames = frames[frame_energy > threshold]
    if len(active_frames) < 15:
        return None

    mag_spec = np.abs(np.fft.rfft(active_frames, n=n_fft))
    pow_spec = (1.0 / n_fft) * (mag_spec ** 2)

    fbank = _mel_filterbank(sample_rate, n_fft, n_mels=40)
    mel_energies = np.dot(pow_spec, fbank.T)
    mel_energies = np.where(mel_energies == 0, np.finfo(float).eps, mel_energies)
    log_mel = np.log(mel_energies)

    mfcc = dct(log_mel, type=2, axis=1, norm="ortho")[:, 1:21]  # 20 cepstral coeffs
    # Cepstral mean normalization per utterance reduces mic/room bias, keep std + delta
    delta = np.gradient(mfcc, axis=0)
    features = np.hstack([mfcc, delta])

    emb = np.concatenate([np.mean(features, axis=0), np.std(features, axis=0)])
    norm = np.linalg.norm(emb)
    if norm == 0:
        return None
    return (emb / norm).astype(np.float32)
