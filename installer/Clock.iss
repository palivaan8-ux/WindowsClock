; Inno Setup script for Clock for Windows.
; Build Clock.exe first with scripts\build_windows_installer.ps1, or run:
;   ISCC.exe installer\Clock.iss

#define MyAppName "Clock for Windows"
#define MyAppVersion "1.0.1"
#define MyAppPublisher "WindowsClock contributors"
#define MyAppURL "https://github.com/palivaan8-ux/WindowsClock"
#define MyAppExeName "Clock.exe"

[Setup]
AppId={{C8D43A2F-5E8C-4D5A-9D18-7B1E5A3C9F20}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}/issues
AppUpdatesURL={#MyAppURL}/releases/latest
AppCopyright=Copyright (c) 2026 WindowsClock contributors
DefaultDirName={autopf}\Clock for Windows
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\dist
OutputBaseFilename=Clock-Setup-{#MyAppVersion}
SetupIconFile=..\assets\icons\app_clock.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
LicenseFile=..\LICENSE
VersionInfoVersion=1.0.1.0
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription={#MyAppName} installer
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion={#MyAppVersion}
VersionInfoCopyright=Copyright (c) 2026 WindowsClock contributors

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\Clock.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion
Source: "..\THIRD_PARTY_NOTICES.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Clock for Windows\Clock"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"
Name: "{autoprograms}\Clock for Windows\Uninstall Clock"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Clock"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,Clock for Windows}"; Flags: nowait postinstall skipifsilent
