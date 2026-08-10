# Signing the portable Windows executable

## Personal self-signed certificate

Run the following in PowerShell on the signing computer. Replace the subject
name with your own stable publisher name:

```powershell
$certificate = New-SelfSignedCertificate `
  -Type CodeSigningCert `
  -Subject "CN=ETO-ze" `
  -CertStoreLocation "Cert:\CurrentUser\My" `
  -KeyAlgorithm RSA `
  -KeyLength 3072 `
  -HashAlgorithm SHA256 `
  -KeyExportPolicy Exportable `
  -NotAfter (Get-Date).AddYears(3)

$certificate.Thumbprint
```

Install the Windows SDK **Signing Tools for Desktop Apps** feature, build the
portable package, then sign and repack it with the included helper:

```powershell
.\sign_release.ps1 -CertificateThumbprint $certificate.Thumbprint
```

The helper signs with SHA-256, requests an RFC 3161 timestamp, verifies the
Authenticode signature, and rebuilds the ZIP. Never distribute the private key
or an exported PFX file.

To trust this personal certificate on one of your own computers, export only
its public certificate and import that `.cer` into both the current user's
`TrustedPublisher` and `Root` stores:

```powershell
Export-Certificate -Cert $certificate -FilePath .\ETO-ze-CodeSigning.cer
Import-Certificate -FilePath .\ETO-ze-CodeSigning.cer -CertStoreLocation Cert:\CurrentUser\TrustedPublisher
Import-Certificate -FilePath .\ETO-ze-CodeSigning.cer -CertStoreLocation Cert:\CurrentUser\Root
```

Repeat the two import commands on each computer you control. Verify the
certificate fingerprint out of band before trusting it. A self-signed
certificate does not establish public SmartScreen reputation.

## Public distribution

For unrelated users, use Microsoft Artifact Signing (formerly Trusted Signing),
a public CA-issued OV/EV code-signing certificate, or Microsoft Store
distribution. Keep the same trusted signing identity for each release so its
publisher reputation can accumulate. Even a new valid OV/EV certificate can
initially receive a SmartScreen reputation warning.

Microsoft references:

- https://learn.microsoft.com/windows/apps/package-and-deploy/smartscreen-reputation
- https://learn.microsoft.com/windows/apps/package-and-deploy/code-signing-options
- https://learn.microsoft.com/windows/win32/seccrypto/signtool
- https://learn.microsoft.com/windows/win32/seccrypto/time-stamping-authenticode-signatures
