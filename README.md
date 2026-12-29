# Windows Voice Unlock (Credential Provider + Voice Service)

> **CRITICAL SAFETY WARNING:**
> Windows Credential Provider seedha `Winlogon.exe` (Windows Sign-in screen) me load hota hai.
> Isse **kabhi bhi direct apne main PC par bina test kiye install na karein**. Pehle **Virtual Machine (VMware / VirtualBox / Hyper-V)** me snapshot lekar test karein, aur apna normal Password/PIN provider kabhi disable na karein.

---

## Project Structure

```text
c:\project\voice lock\
├── README.md
├── voice_service\
│   ├── requirements.txt
│   ├── enroll_voice.py          # Aawaz record karke voiceprint.npy banata hai
│   ├── voice_service.py         # Named Pipe server (\\.\pipe\VoiceUnlockPipe) + voice_service.log
│   ├── install_task.bat         # Admin se SYSTEM startup task register karta hai
│   └── uninstall_task.bat       # Startup task hatane ke liye
└── cred_provider\
    ├── guid.h                   # Ready-to-use unique CLSID_VoiceCredProvider
    ├── VoicePipeClient.h        # C++ Named Pipe + DPAPI helper header
    ├── VoicePipeClient.cpp      # C++ Named Pipe + DPAPI helper implementation
    ├── VoiceCredProvider_Snippet.cpp  # Microsoft V2 Sample me integration code
    ├── register.reg             # Registry me DLL register karne ke liye (GUID pre-filled)
    └── unregister.reg           # Safely uninstall karne ke liye (GUID pre-filled)
```

---

## Step 1: Python Voice Service Setup

1. Python 3.10+ install karein aur dependencies install karein:
   ```cmd
   cd "c:\project\voice lock\voice_service"
   pip install -r requirements.txt
   ```
   *(Note: `resemblyzer` ke liye `torch` bhi install hoga. CPU version kaafi hai.)*

2. Apni aawaz enroll karein (3 samples record honge):
   ```cmd
   python enroll_voice.py
   ```
   Isse `voiceprint.npy` file ban jayegi.

3. Test mode me voice verification check karein:
   ```cmd
   python voice_service.py --test
   ```

4. Background Named Pipe server chalayein (testing ke liye Admin CMD me):
   ```cmd
   python voice_service.py
   ```
   *(Production / Boot login ke liye is script ko **NSSM** ya **Task Scheduler (At startup, SYSTEM account)** se background service ke roop me chalayein.)*

---

## Step 2: C++ Credential Provider DLL Build Karein

1. **Visual Studio 2022** install karein with:
   - **Desktop development with C++**
   - **Windows 10/11 SDK**
2. Microsoft ka official **Credential Provider V2 Sample** download karein:
   - Repo: `microsoft/Windows-classic-samples`
   - Path: `Samples/Win7Samples/security/credentialproviders/`
3. Visual Studio me project open karein:
   - `VoicePipeClient.h` aur `VoicePipeClient.cpp` ko project me add karein.
   - `VoiceCredProvider_Snippet.cpp` ke hisaab se `CSampleCredential::GetSerialization` aur `CSampleProvider::SetUsageScenario` update karein.
   - `Tools -> Create GUID` se ek naya **GUID** banayein aur `guid.h` + `register.reg` me daalein.
4. **Release | x64** par build karein -> `VoiceCredProvider.dll` banegi.

---

## Step 3: VM me Register aur Test Karein

1. `VoiceCredProvider.dll` ko `C:\Windows\System32\` me copy karein.
2. `cred_provider\register.reg` me `{REPLACE-WITH-YOUR-GUID}` ko apne GUID se replace karke double-click (merge) karein.
3. `Win + L` dabakar Lock screen par **Voice Unlock** tile test karein.
4. Agar hatana ho, to `unregister.reg` run karein aur `System32` se DLL delete karein.
