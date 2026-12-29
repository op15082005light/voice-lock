"""Background Named Pipe server for Windows Voice Unlock speaker verification."""

import argparse
import logging
from pathlib import Path
import numpy as np
import sounddevice as sd
import win32pipe
import win32file
import win32security
import pywintypes
from voice_features import extract_voiceprint

PIPE_NAME = r"\\.\pipe\VoiceUnlockPipe"
SAMPLE_RATE = 16000
DURATION_SEC = 4
SIMILARITY_THRESHOLD = 0.82
BASE_DIR = Path(__file__).resolve().parent
VOICEPRINT_PATH = BASE_DIR / "voiceprint.npy"
LOG_PATH = BASE_DIR / "voice_service.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_PATH, encoding="utf-8"),
        logging.StreamHandler(),
    ],
)



def load_voiceprint() -> np.ndarray:
    """Load the enrolled speaker embedding from disk."""
    if not VOICEPRINT_PATH.exists():
        raise FileNotFoundError(
            f"Voiceprint not found at {VOICEPRINT_PATH}. Pehle enroll_voice.py chalayein."
        )
    emb = np.load(VOICEPRINT_PATH)
    return emb / np.linalg.norm(emb)


def verify_speaker(target_emb: np.ndarray) -> tuple[bool, float]:
    """Record audio from microphone and compare cosine similarity with enrolled voiceprint."""
    audio = sd.rec(
        int(DURATION_SEC * SAMPLE_RATE),
        samplerate=SAMPLE_RATE,
        channels=1,
        dtype="float32",
    )
    sd.wait()
    test_emb = extract_voiceprint(audio.flatten(), SAMPLE_RATE)
    if test_emb is None:
        return False, 0.0

    similarity = float(np.dot(target_emb, test_emb))
    return similarity >= SIMILARITY_THRESHOLD, similarity


def create_pipe_security_attributes() -> win32security.SECURITY_ATTRIBUTES:
    """Allow LocalSystem / Winlogon and Administrators to connect to the named pipe."""
    sa = win32security.SECURITY_ATTRIBUTES()
    sd_sec = win32security.SECURITY_DESCRIPTOR()
    # Allow authenticated / system access on the same machine
    sd_sec.SetSecurityDescriptorDacl(1, None, 0)
    sa.SECURITY_DESCRIPTOR = sd_sec
    return sa


def run_pipe_server() -> None:
    """Listen on the named pipe and respond OK/FAIL to VERIFY requests."""
    target_emb = load_voiceprint()
    sa = create_pipe_security_attributes()

    logging.info("Voice Verification Pipe Server listening on %s ...", PIPE_NAME)
    while True:
        pipe = win32pipe.CreateNamedPipe(
            PIPE_NAME,
            win32pipe.PIPE_ACCESS_DUPLEX,
            win32pipe.PIPE_TYPE_MESSAGE | win32pipe.PIPE_READMODE_MESSAGE | win32pipe.PIPE_WAIT,
            1,
            1024,
            1024,
            0,
            sa,
        )
        try:
            win32pipe.ConnectNamedPipe(pipe, None)
            _, data = win32file.ReadFile(pipe, 1024)
            command = data.decode("utf-8", errors="ignore").strip()

            if command == "VERIFY":
                logging.info("Received VERIFY request. Listening...")
                matched, score = verify_speaker(target_emb)
                logging.info("Match=%s, Score=%.3f", matched, score)
                reply = b"OK" if matched else b"FAIL"
            else:
                reply = b"UNKNOWN"

            win32file.WriteFile(pipe, reply)
        except pywintypes.error as exc:
            logging.error("Pipe error: %s", exc)
        finally:
            win32file.DisconnectNamedPipe(pipe)
            win32file.CloseHandle(pipe)


def main() -> None:
    parser = argparse.ArgumentParser(description="Voice Unlock verification service.")
    parser.add_argument("--test", action="store_true", help="Run a single local mic test.")
    args = parser.parse_args()

    if args.test:
        target_emb = load_voiceprint()
        input(f"Enter dabayein aur {DURATION_SEC}s tak bolein...")
        matched, score = verify_speaker(target_emb)
        print(f"Result: {'UNLOCK OK' if matched else 'FAIL'} (Similarity: {score:.3f}, Threshold: {SIMILARITY_THRESHOLD})")
        return

    run_pipe_server()


if __name__ == "__main__":
    main()
