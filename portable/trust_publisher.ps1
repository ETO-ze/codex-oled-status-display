$ErrorActionPreference = "Stop"

$certificatePath = Join-Path $PSScriptRoot "ETO-ze-CodeSigning.cer"
if (-not (Test-Path -LiteralPath $certificatePath)) {
    throw "Publisher certificate not found: $certificatePath"
}

Import-Certificate -FilePath $certificatePath -CertStoreLocation Cert:\CurrentUser\TrustedPublisher | Out-Null
Import-Certificate -FilePath $certificatePath -CertStoreLocation Cert:\CurrentUser\Root | Out-Null

Write-Output "Trusted publisher installed for the current Windows user."
