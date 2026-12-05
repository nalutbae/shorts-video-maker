; Inno Setup script: one setup.exe that installs Shorts Video Maker.
; Built by ..\..\build_windows.bat (needs Inno Setup 6.3+), which passes:
;   /DAppVersion=0.2.0  /DAppDir=<dist\ShortsVideoMaker>  /DLicenseFile=<UTF-8 BOM txt>
;   /DOutputDir=<dist>  /DOutputName=ShortsVideoMaker-0.2.0-windows-x64-setup
;
; Installs per user by default (no administrator rights, no UAC prompt) into
; %LOCALAPPDATA%\Programs\ShortsVideoMaker; "install for all users" is offered.
; The app writes only to %LOCALAPPDATA%\ShortsVideoMaker, never to its own folder.

#ifndef AppVersion
  #error AppVersion is not defined (run build_windows.bat)
#endif
#ifndef AppDir
  #error AppDir is not defined (run build_windows.bat)
#endif

#define AppName "Shorts Video Maker"
#define AppExe "ShortsVideoMaker.exe"

[Setup]
; Never change AppId: it links upgrades and the uninstaller of every version.
AppId={{6F0C2B8E-4A57-4C1B-9E3D-7B2A5D9C1E40}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Do-young Seo (nalutbae)
AppPublisherURL=https://github.com/nalutbae
AppSupportURL=https://github.com/nalutbae/shorts-video-maker
AppContact=nalutbae@gmail.com
VersionInfoVersion={#AppVersion}
DefaultDirName={autopf}\ShortsVideoMaker
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
LicenseFile={#LicenseFile}
OutputDir={#OutputDir}
OutputBaseFilename={#OutputName}
SetupIconFile=..\..\assets\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
LZMAUseSeparateProcess=yes
CloseApplications=yes
RestartApplications=no
#ifdef DiskSpanning
; very large (CUDA) builds: setup.exe + setup-N.bin files, keep them together
DiskSpanning=yes
DiskSliceSize=max
#endif

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
#if FileExists(AddBackslash(CompilerPath) + "Languages\Korean.isl")
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"
#endif
#if FileExists(AddBackslash(CompilerPath) + "Languages\ChineseSimplified.isl")
Name: "chinesesimplified"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"
#endif

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; remove files of the previous version (bundled libraries change between versions)
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#AppDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
