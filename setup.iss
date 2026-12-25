; iscc /DAppName="Driftbar" /DAppVer=1.0.0 /DAppIdName=Driftbar /DExe=Driftbar.exe /DSrc=dist\win-unpacked /DIcon=icon.ico setup.iss
#ifndef Startup
  #define Startup "0"
#endif
[Setup]
AppId={#AppIdName}
AppName={#AppName}
AppVersion={#AppVer}
VersionInfoVersion={#AppVer}
DefaultDirName={autopf}\{#AppIdName}
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
OutputDir=out
OutputBaseFilename={#AppIdName}-Setup-{#AppVer}
SetupIconFile={#Icon}
UninstallDisplayIcon={app}\{#Exe}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=no
[Tasks]
Name: desktopicon; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
[Files]
Source: "{#Src}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs
[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#Exe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#Exe}"; Tasks: desktopicon
#if Startup == "1"
Name: "{userstartup}\{#AppName}"; Filename: "{app}\{#Exe}"
#endif
[Run]
Filename: "{app}\{#Exe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall
[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/F /IM ""{#Exe}"""; Flags: runhidden; RunOnceId: "stop"
[Code]
function PrepareToInstall(var NeedsRestart: Boolean): String;
var R: Integer;
begin
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM "{#Exe}"', '', SW_HIDE, ewWaitUntilTerminated, R);
  Sleep(800);
end;
