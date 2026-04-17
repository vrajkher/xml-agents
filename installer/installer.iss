; Inno Setup script for Hermes Agent.
;
; Produces HermesSetup.exe — a signed-ready Windows installer that ships
; HermesSetup.bat + bootstrap.ps1 + the entire repo as its payload.  On
; install it extracts to %LOCALAPPDATA%\Hermes\setup and runs the PowerShell
; bootstrap, which does the heavy lifting.
;
; Build with:  iscc.exe installer.iss   (Inno Setup 6+)

#define AppName       "Hermes Agent"
#define AppVersion    "0.1.0"
#define AppPublisher  "Hermes"
#define AppURL        "https://example.com/hermes"
#define SetupBaseName "HermesSetup"

[Setup]
AppId={{6E7B8F55-1C80-4AE8-9D21-5E2E3C6B9F01}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppURL}
DefaultDirName={localappdata}\Hermes\setup
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=admin
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=output
OutputBaseFilename={#SetupBaseName}
Compression=lzma2/max
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64
WizardStyle=modern
UninstallDisplayIcon={app}\icon.ico
SetupLogging=yes
CloseApplications=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "autostart"; Description: "Start Hermes when I log in"; GroupDescription: "Runtime:"

[Files]
; Ship the full repository so bootstrap.ps1 doesn't need network access to git clone.
Source: "..\*"; DestDir: "{app}\repo"; Excludes: "installer\output\*,.git\*,*.pyc,__pycache__\*,.venv\*,venv\*"; Flags: recursesubdirs ignoreversion
Source: "bootstrap.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "HermesSetup.bat"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Hermes\Configure Hermes"; Filename: "{localappdata}\Hermes\venv\Scripts\pythonw.exe"; Parameters: """{localappdata}\Hermes\app\installer\installer_gui.py"""
Name: "{autoprograms}\Hermes\Hermes Agent";     Filename: "{localappdata}\Hermes\venv\Scripts\pythonw.exe"; Parameters: "-m hermes"

[Run]
; Run the bootstrap with admin rights.  Use -RepoUrl "" to force it to copy from the shipped repo instead of cloning.
Filename: "powershell.exe"; \
  Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\bootstrap.ps1"" -RepoUrl ""file:///{app}\repo"" {code:AutostartFlag}"; \
  StatusMsg: "Installing Hermes Agent (this can take a few minutes)..."; \
  Flags: runhidden waituntilterminated

[UninstallRun]
Filename: "schtasks"; Parameters: "/Delete /F /TN HermesAgent"; Flags: runhidden

[UninstallDelete]
Type: filesandordirs; Name: "{localappdata}\Hermes\venv"
Type: filesandordirs; Name: "{localappdata}\Hermes\app"
Type: files;          Name: "{localappdata}\Hermes\install.log"

[Code]
function AutostartFlag(Param: string): string;
begin
  if WizardIsTaskSelected('autostart') then
    Result := ''
  else
    Result := '-NoAutostart';
end;
