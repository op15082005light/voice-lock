// Integration snippet for Microsoft's official V2CredentialProvider sample:
// Samples/Win7Samples/security/credentialproviders/samplev2credentialprovider
//
// 1. In CSampleProvider::SetUsageScenario:
//    Allow CPUS_LOGON and CPUS_UNLOCK_WORKSTATION so it appears on Boot and Win+L.
//
// 2. In CSampleCredential::GetSerialization:
//    Call VoiceUnlock::RequestVoiceVerification(), load DPAPI credentials, and
//    pack KERB_INTERACTIVE_UNLOCK_LOGON for Winlogon.

#include "VoicePipeClient.h"
#include <credentialprovider.h>
#include <ntsecapi.h>

HRESULT VoiceUnlock_GetSerialization(
    CREDENTIAL_PROVIDER_GET_SERIALIZATION_RESPONSE* pcpgsr,
    CREDENTIAL_PROVIDER_CREDENTIAL_SERIALIZATION* pcpcs,
    PWSTR* ppwszOptionalStatusText,
    CREDENTIAL_PROVIDER_STATUS_ICON* pcpsiOptionalStatusIcon)
{
    *pcpgsr = CPGSR_NO_CREDENTIAL_NOT_FINISHED;

    if (!VoiceUnlock::RequestVoiceVerification(10000)) {
        *ppwszOptionalStatusText = nullptr; // Optionally SHStrDupW(L"Voice match failed", ...)
        *pcpsiOptionalStatusIcon = CPSI_ERROR;
        return S_OK;
    }

    std::wstring username;
    std::wstring password;
    const std::wstring credsPath = L"C:\\project\\voice lock\\voice_service\\creds.dpapi";

    if (!VoiceUnlock::LoadDecryptedCredentials(credsPath, username, password)) {
        *pcpsiOptionalStatusIcon = CPSI_ERROR;
        return E_FAIL;
    }

    // Use Microsoft sample's KerbInteractiveUnlockLogonInit + KerbInteractiveUnlockLogonPack
    // helpers with `username` and `password`, then set:
    //   pcpcs->clsidCredentialProvider = CLSID_CSample;
    //   pcpcs->ulAuthenticationPackage = ...;
    //   *pcpgsr = CPGSR_RETURN_CREDENTIAL_FINISHED;
    // Remember to SecureZeroMemory on `password` after packing!

    SecureZeroMemory(&password[0], password.size() * sizeof(wchar_t));
    return S_OK;
}
