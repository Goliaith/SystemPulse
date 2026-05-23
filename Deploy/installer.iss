[Setup]
AppName=SystemPulse
AppVersion=1.0.0
AppPublisher=Storm
AppPublisherURL=https://github.com/yourusername/SystemPulse
DefaultDirName={autopf}\SystemPulse
DefaultGroupName=SystemPulse
OutputDir=Output
OutputBaseFilename=SystemPulse_Setup
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesInstallIn64BitMode=x64compatible

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Additional icons:"; Flags: unchecked
Name: "startup"; Description: "Start SystemPulse when Windows starts"; GroupDescription: "Startup options:"; Flags: unchecked

[Files]
Source: "dist\SystemPulse\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\SystemPulse"; Filename: "{app}\SystemPulse.exe"
Name: "{group}\Uninstall SystemPulse"; Filename: "{uninstallexe}"
Name: "{autodesktop}\SystemPulse"; Filename: "{app}\SystemPulse.exe"; Tasks: desktopicon; Comment: "Launch SystemPulse"

[Run]
Filename: "{app}\SystemPulse.exe"; Description: "Launch SystemPulse"; Flags: nowait postinstall skipifsilent

[Code]
procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    if IsTaskSelected('startup') then
    begin
      RegWriteStringValue(HKEY_CURRENT_USER, 
        'Software\Microsoft\Windows\CurrentVersion\Run', 
        'SystemPulse', 
        '"' + ExpandConstant('{app}\SystemPulse.exe') + '" --minimized');
    end;
  end;
end;