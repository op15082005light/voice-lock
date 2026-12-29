#include "VoicePipeClient.h"
#include <wincrypt.h>
#include <fstream>
#include <vector>

#pragma comment(lib, "Crypt32.lib")

namespace VoiceUnlock {

namespace {

constexpr wchar_t kPipeName[] = L"\\\\.\\pipe\\VoiceUnlockPipe";

std::wstring Utf8ToWide(const std::string& utf8) {
    if (utf8.empty()) return L"";
    int len = MultiByteToWideChar(CP_UTF8, 0, utf8.data(), static_cast<int>(utf8.size()), nullptr, 0);
    std::wstring wide(len, L'\0');
    MultiByteToWideChar(CP_UTF8, 0, utf8.data(), static_cast<int>(utf8.size()), &wide[0], len);
    return wide;
}

}  // namespace

bool RequestVoiceVerification(DWORD timeoutMs) {
    if (!WaitNamedPipeW(kPipeName, timeoutMs)) {
        return false;
    }

    HANDLE pipe = CreateFileW(
        kPipeName,
        GENERIC_READ | GENERIC_WRITE,
        0,
        nullptr,
        OPEN_EXISTING,
        0,
        nullptr);

    if (pipe == INVALID_HANDLE_VALUE) {
        return false;
    }

    DWORD mode = PIPE_READMODE_MESSAGE;
    SetNamedPipeHandleState(pipe, &mode, nullptr, nullptr);

    const char cmd[] = "VERIFY";
    DWORD bytesWritten = 0;
    bool ok = false;

    if (WriteFile(pipe, cmd, sizeof(cmd) - 1, &bytesWritten, nullptr)) {
        char buffer[128] = {};
        DWORD bytesRead = 0;
        if (ReadFile(pipe, buffer, sizeof(buffer) - 1, &bytesRead, nullptr)) {
            std::string reply(buffer, bytesRead);
            ok = (reply == "OK");
        }
    }

    CloseHandle(pipe);
    return ok;
}

bool LoadDecryptedCredentials(
    const std::wstring& dpapiFilePath,
    std::wstring& outUsername,
    std::wstring& outPassword) {
    std::ifstream file(dpapiFilePath, std::ios::binary | std::ios::ate);
    if (!file.is_open()) {
        return false;
    }

    std::streamsize size = file.tellg();
    if (size <= 0) {
        return false;
    }
    file.seekg(0, std::ios::beg);

    std::vector<BYTE> encrypted(static_cast<size_t>(size));
    if (!file.read(reinterpret_cast<char*>(encrypted.data()), size)) {
        return false;
    }

    DATA_BLOB inBlob{ static_cast<DWORD>(encrypted.size()), encrypted.data() };
    DATA_BLOB outBlob{};

    if (!CryptUnprotectData(&inBlob, nullptr, nullptr, nullptr, nullptr, 0, &outBlob)) {
        return false;
    }

    std::string decrypted(reinterpret_cast<char*>(outBlob.pbData), outBlob.cbData);
    SecureZeroMemory(outBlob.pbData, outBlob.cbData);
    LocalFree(outBlob.pbData);

    size_t sep = decrypted.find('\n');
    if (sep == std::string::npos) {
        SecureZeroMemory(&decrypted[0], decrypted.size());
        return false;
    }

    outUsername = Utf8ToWide(decrypted.substr(0, sep));
    outPassword = Utf8ToWide(decrypted.substr(sep + 1));
    SecureZeroMemory(&decrypted[0], decrypted.size());
    return !outUsername.empty();
}

}  // namespace VoiceUnlock
