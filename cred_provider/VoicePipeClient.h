#pragma once

#include <windows.h>
#include <string>

namespace VoiceUnlock {

// Calls \\.\pipe\VoiceUnlockPipe with "VERIFY" and returns true if service replies "OK".
bool RequestVoiceVerification(DWORD timeoutMs = 10000);

// Decrypts DPAPI-protected "username\npassword" file created by enroll_voice.py --with-creds.
bool LoadDecryptedCredentials(
    const std::wstring& dpapiFilePath,
    std::wstring& outUsername,
    std::wstring& outPassword);

}  // namespace VoiceUnlock
