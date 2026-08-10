#define MyAppName "Codex OLED"
#define MyAppVersion "1.0.2"
#define MyAppPublisher "ETO-ze"
#define MyAppExeName "CodexOLED.exe"

[Setup]
AppId={{D381C1A6-1B4F-49D4-9C19-63CBA8F021D7}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\CodexOLED
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\release
OutputBaseFilename=CodexOLED-Setup-Windows-x64
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
LicenseFile=..\LICENSE
UninstallDisplayIcon={app}\{#MyAppExeName}
CloseApplications=force
RestartApplications=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
SetupLogging=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop icon"; GroupDescription: "Additional shortcuts:"; Flags: checkedonce
Name: "startupicon"; Description: "Start Codex OLED when I sign in to Windows"; GroupDescription: "Automatic startup:"; Flags: checkedonce

[Files]
Source: "..\release\CodexOLED-Portable\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autodesktop}\Codex OLED"; Filename: "{app}\{#MyAppExeName}"; Parameters: "--show"; WorkingDir: "{app}"; Tasks: desktopicon
Name: "{userstartup}\Codex OLED Status Display"; Filename: "{app}\{#MyAppExeName}"; Parameters: "--hidden"; WorkingDir: "{app}"; Tasks: startupicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Parameters: "--show"; Description: "Launch Codex OLED Control Center"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: files; Name: "{app}\status.json"
Type: files; Name: "{app}\CodexOLED.log"
Type: dirifempty; Name: "{app}"

[Code]
procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
begin
  if CurStep = ssInstall then
    Exec(ExpandConstant('{cmd}'), '/C taskkill /IM CodexOLED.exe /F >nul 2>&1', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
end;
