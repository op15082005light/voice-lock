"""Full-screen Voice Lock overlay using enrolled voiceprint.npy and a salted backup PIN."""

import argparse
from datetime import datetime
import getpass
import hashlib
import hmac
import json
from pathlib import Path
import secrets
import threading
import tkinter as tk
import numpy as np
import sounddevice as sd
from voice_features import extract_voiceprint

BASE_DIR = Path(__file__).resolve().parent
VOICEPRINT_PATH = BASE_DIR / "voiceprint.npy"
PIN_PATH = BASE_DIR / "pin.json"

SAMPLE_RATE = 16000
DURATION_SEC = 4
SIMILARITY_THRESHOLD = 0.82


def _hash_pin(pin: str, salt_hex: str) -> str:
    return hashlib.pbkdf2_hmac(
        "sha256", pin.encode("utf-8"), bytes.fromhex(salt_hex), 100_000
    ).hex()


def set_backup_pin() -> None:
    """Prompt for and save a salted PBKDF2-hashed backup PIN."""
    while True:
        pin = getpass.getpass("Naya Backup PIN daalein (kam se kam 4 digits): ").strip()
        if len(pin) < 4:
            print("PIN kam se kam 4 characters ka hona chahiye.")
            continue
        confirm = getpass.getpass("Confirm Backup PIN: ").strip()
        if pin != confirm:
            print("PIN match nahi hua, dobara try karein.")
            continue
        break

    salt_hex = secrets.token_hex(16)
    PIN_PATH.write_text(
        json.dumps({"salt": salt_hex, "hash": _hash_pin(pin, salt_hex)}),
        encoding="utf-8",
    )
    print(f"Backup PIN saved: {PIN_PATH}")


def verify_backup_pin(pin: str) -> bool:
    """Verify entered PIN against stored salted hash."""
    if not PIN_PATH.exists():
        return False
    data = json.loads(PIN_PATH.read_text(encoding="utf-8"))
    expected = data["hash"]
    actual = _hash_pin(pin, data["salt"])
    return hmac.compare_digest(expected, actual)


def load_voiceprint() -> np.ndarray:
    """Load normalized speaker embedding."""
    if not VOICEPRINT_PATH.exists():
        raise FileNotFoundError(
            f"Voiceprint not found at {VOICEPRINT_PATH}. Pehle enroll_voice.py chalayein."
        )
    emb = np.load(VOICEPRINT_PATH)
    return emb / np.linalg.norm(emb)


class VoiceLockApp:
    """Topmost fullscreen tkinter lock screen with Voice + Backup PIN unlock."""

    def __init__(self, target_emb: np.ndarray) -> None:
        self.target_emb = target_emb
        self.listening = False

        self.root = tk.Tk()
        self.root.title("Voice Lock")
        self.root.configure(bg="#0f172a")
        self.root.attributes("-fullscreen", True)
        self.root.attributes("-topmost", True)
        self.root.protocol("WM_DELETE_WINDOW", lambda: None)
        self.root.bind("<Escape>", lambda _e: None)

        container = tk.Frame(self.root, bg="#0f172a")
        container.place(relx=0.5, rely=0.5, anchor="center")

        self.time_label = tk.Label(
            container, text="", font=("Segoe UI", 56, "bold"), fg="#f8fafc", bg="#0f172a"
        )
        self.time_label.pack(pady=(0, 6))

        self.date_label = tk.Label(
            container, text="", font=("Segoe UI", 16), fg="#94a3b8", bg="#0f172a"
        )
        self.date_label.pack(pady=(0, 32))

        self.status_label = tk.Label(
            container,
            text="Locked — Button dabakar apna secret phrase bolein",
            font=("Segoe UI", 15),
            fg="#38bdf8",
            bg="#0f172a",
        )
        self.status_label.pack(pady=(0, 18))

        self.voice_btn = tk.Button(
            container,
            text="Unlock with Voice",
            font=("Segoe UI", 14, "bold"),
            fg="#0f172a",
            bg="#38bdf8",
            activebackground="#7dd3fc",
            relief="flat",
            padx=28,
            pady=12,
            cursor="hand2",
            command=self.start_voice_check,
        )
        self.voice_btn.pack(pady=(0, 28))

        pin_frame = tk.Frame(container, bg="#1e293b", padx=20, pady=16)
        pin_frame.pack()

        tk.Label(
            pin_frame,
            text="Backup PIN:",
            font=("Segoe UI", 11),
            fg="#cbd5e1",
            bg="#1e293b",
        ).pack(side="left", padx=(0, 10))

        self.pin_entry = tk.Entry(
            pin_frame,
            show="*",
            font=("Segoe UI", 13),
            width=14,
            bg="#0f172a",
            fg="#f8fafc",
            insertbackground="#f8fafc",
            relief="flat",
        )
        self.pin_entry.pack(side="left", padx=(0, 10))
        self.pin_entry.bind("<Return>", lambda _e: self.check_pin())

        tk.Button(
            pin_frame,
            text="Unlock",
            font=("Segoe UI", 11, "bold"),
            fg="#f8fafc",
            bg="#334155",
            activebackground="#475569",
            relief="flat",
            padx=14,
            pady=5,
            cursor="hand2",
            command=self.check_pin,
        ).pack(side="left")

        self._update_clock()

    def _update_clock(self) -> None:
        now = datetime.now()
        self.time_label.config(text=now.strftime("%I:%M %p"))
        self.date_label.config(text=now.strftime("%A, %d %B %Y"))
        self.root.after(1000, self._update_clock)

    def start_voice_check(self) -> None:
        if self.listening:
            return
        self.listening = True
        self.voice_btn.config(state="disabled", text="Listening (4s)...")
        self.status_label.config(text="Sun raha hoon... Ab bolein!", fg="#facc15")
        threading.Thread(target=self._verify_worker, daemon=True).start()

    def _verify_worker(self) -> None:
        try:
            audio = sd.rec(
                int(DURATION_SEC * SAMPLE_RATE),
                samplerate=SAMPLE_RATE,
                channels=1,
                dtype="float32",
            )
            sd.wait()
            test_emb = extract_voiceprint(audio.flatten(), SAMPLE_RATE)
            if test_emb is None:
                self.root.after(0, self._on_voice_result, False, 0.0)
                return

            score = float(np.dot(self.target_emb, test_emb))
            self.root.after(0, self._on_voice_result, score >= SIMILARITY_THRESHOLD, score)
        except Exception as exc:
            self.root.after(0, self._on_voice_error, str(exc))

    def _on_voice_result(self, matched: bool, score: float) -> None:
        self.listening = False
        self.voice_btn.config(state="normal", text="Unlock with Voice")
        if matched:
            self.status_label.config(
                text=f"Voice Matched ({score:.3f}) — Unlocking...", fg="#4ade80"
            )
            self.root.after(350, self.root.destroy)
        else:
            self.status_label.config(
                text=f"Match Failed (Score: {score:.3f}) — Dobara bolein ya PIN daalein",
                fg="#f87171",
            )

    def _on_voice_error(self, msg: str) -> None:
        self.listening = False
        self.voice_btn.config(state="normal", text="Unlock with Voice")
        self.status_label.config(text=f"Mic error: {msg}", fg="#f87171")

    def check_pin(self) -> None:
        pin = self.pin_entry.get().strip()
        self.pin_entry.delete(0, "end")
        if verify_backup_pin(pin):
            self.root.destroy()
        else:
            self.status_label.config(text="Galat Backup PIN!", fg="#f87171")

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    parser = argparse.ArgumentParser(description="Full-screen Python Voice Lock.")
    parser.add_argument("--set-pin", action="store_true", help="Set or update backup PIN.")
    args = parser.parse_args()

    if args.set_pin or not PIN_PATH.exists():
        set_backup_pin()
        if args.set_pin:
            return

    target_emb = load_voiceprint()
    VoiceLockApp(target_emb).run()


if __name__ == "__main__":
    main()
