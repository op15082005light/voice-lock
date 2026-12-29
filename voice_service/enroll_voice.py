"""Enroll the user's voiceprint and optionally encrypt Windows credentials via DPAPI."""

import argparse
from pathlib import Path
import getpass
import numpy as np
import sounddevice as sd
import win32crypt
from voice_features import extract_voiceprint

SAMPLE_RATE = 16000
DURATION_SEC = 4
NUM_SAMPLES = 3
BASE_DIR = Path(__file__).resolve().parent
VOICEPRINT_PATH = BASE_DIR / "voiceprint.npy"
CREDS_PATH = BASE_DIR / "creds.dpapi"


def record_sample(index: int) -> np.ndarray:
    """Record a single audio sample from the default microphone."""
    input(f"\n[{index}/{NUM_SAMPLES}] Enter dabayein aur {DURATION_SEC}s tak apna secret phrase bolein...")
    print("Recording...")
    audio = sd.rec(
        int(DURATION_SEC * SAMPLE_RATE),
        samplerate=SAMPLE_RATE,
        channels=1,
        dtype="float32",
    )
    sd.wait()
    print("Done.")
    return audio.flatten()


def enroll_voice() -> None:
    """Record multiple voice samples and save the normalized mean speaker embedding."""
    embeddings = []

    i = 1
    while i <= NUM_SAMPLES:
        raw = record_sample(i)
        emb = extract_voiceprint(raw, SAMPLE_RATE)
        if emb is None:
            print("Aawaz bahut dheemi thi ya sunai nahi di. Dobara bolein.")
            continue
        embeddings.append(emb)
        i += 1

    mean_emb = np.mean(embeddings, axis=0)
    mean_emb = mean_emb / np.linalg.norm(mean_emb)
    np.save(VOICEPRINT_PATH, mean_emb)
    print(f"\nVoiceprint saved successfully: {VOICEPRINT_PATH}")


def enroll_windows_creds() -> None:
    """Encrypt Windows username and password using DPAPI for local Credential Provider use."""
    print("\n--- Windows Credential Setup (DPAPI Encrypted) ---")
    print("Note: Ye sirf aapke local PC par encrypted save hoga.")
    username = input("Windows Username (e.g. .\\Username or DOMAIN\\User): ").strip()
    password = getpass.getpass("Windows Password: ")

    payload = f"{username}\n{password}".encode("utf-8")
    # CRYPTPROTECT_LOCAL_MACHINE (0x4) allows SYSTEM / Winlogon on the same machine to decrypt
    encrypted = win32crypt.CryptProtectData(payload, "VoiceUnlockCreds", None, None, None, 0x4)
    CREDS_PATH.write_bytes(encrypted)
    print(f"Encrypted credentials saved: {CREDS_PATH}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Enroll voiceprint for Windows Voice Unlock.")
    parser.add_argument(
        "--with-creds",
        action="store_true",
        help="Also store DPAPI-encrypted Windows username/password.",
    )
    parser.add_argument(
        "--creds-only",
        action="store_true",
        help="Only update DPAPI-encrypted Windows username/password without re-recording voice.",
    )
    args = parser.parse_args()

    if not args.creds_only:
        enroll_voice()
    if args.with_creds or args.creds_only:
        enroll_windows_creds()


if __name__ == "__main__":
    main()
