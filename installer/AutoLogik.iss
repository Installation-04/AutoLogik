; Installateur Inno Setup. Construit par le workflow Release :  iscc /DAppVersion=3.2.0 installer\AutoLogik.iss
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define AppName "AutoLogik"
#define AppExe "AutoLogik.exe"

[Setup]
; Identifiant fixe : permet les mises à jour par-dessus et la désinstallation propre.
AppId={{7D4C2C0E-5B0A-4E1B-9D55-AD0710610601}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=AutoLogik
AppPublisherURL=https://github.com/Installation-04/AutoLogik
AppSupportURL=https://github.com/Installation-04/AutoLogik/issues
AppUpdatesURL=https://github.com/Installation-04/AutoLogik/releases/latest
VersionInfoVersion={#AppVersion}
; Par défaut : installation pour l'utilisateur courant (sans droits administrateur) dans %LOCALAPPDATA%\Programs.
; Le choix « pour tous les utilisateurs » est proposé au lancement.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
SetupIconFile=..\packaging\AutoLogik.ico
LicenseFile=..\LICENSE
OutputDir=..\dist
OutputBaseFilename=AutoLogik-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\{#AppExe}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

; Les programmes et réglages de l'utilisateur (%APPDATA%\AutoLogik) ne sont jamais supprimés à la désinstallation.
