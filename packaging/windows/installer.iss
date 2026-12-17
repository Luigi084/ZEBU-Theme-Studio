; Installeur Windows (Inno Setup 6) :
;   iscc /DAppVersion=0.1.0 packaging\windows\installer.iss
; Il prend le dossier dist\zebu-theme-studio produit par PyInstaller.
; Installation pour l'utilisateur seul : pas de demande d'administrateur, et la mise à jour automatique
; peut remplacer le Studio sans fenêtre de confirmation (/SILENT /update=1 relance le Studio à la fin).

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define AppName "ZEBU Theme Studio"
#define AppExe "ZEBU Theme Studio.exe"

[Setup]
AppId={{6C2B7E0A-5D7B-4E43-9D0E-3A9F2C8B71E4}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Luigi Laplace
AppPublisherURL=https://github.com/Luigi084/ZEBU-Theme-Studio
AppSupportURL=https://github.com/Luigi084/ZEBU-Theme-Studio/issues
AppUpdatesURL=https://github.com/Luigi084/ZEBU-Theme-Studio/releases
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
LicenseFile=..\..\LICENSE
OutputDir=..\out
OutputBaseFilename=ZEBU-Theme-Studio-{#AppVersion}-setup
SetupIconFile=..\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "de"; MessagesFile: "compiler:Languages\German.isl"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "it"; MessagesFile: "compiler:Languages\Italian.isl"
Name: "pt"; MessagesFile: "compiler:Languages\Portuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\..\dist\zebu-theme-studio\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "package-format"; DestDir: "{app}"; Flags: ignoreversion

[InstallDelete]
; une mise à jour remplace tout le dossier interne : pas de reste d'une ancienne version
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
Filename: "{app}\{#AppExe}"; Flags: nowait; Check: IsUpdate

[Code]
function IsUpdate: Boolean;
begin
  Result := ExpandConstant('{param:update|0}') = '1';
end;
