; Inno Setup script for iToWin by Civora  (https://jrsoftware.org/isinfo.php)
; Build:  iscc installer\iToWin.iss   (after running PyInstaller)

#define AppName "iToWin"
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{4FD42D09-D0CA-402D-BAD3-789593AB59C6}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Civora Technologies
AppPublisherURL=https://github.com/ravindudilshanyk/itowin
AppSupportURL=https://github.com/ravindudilshanyk/itowin/issues
DefaultDirName={autopf}\Civora\iToWin
DefaultGroupName=Civora
DisableProgramGroupPage=yes
LicenseFile=..\LICENSE
OutputDir=..\dist-installer
OutputBaseFilename=iToWin-Setup-{#AppVersion}
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\iToWin.exe
UninstallDisplayName=iToWin by Civora
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\iToWin\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\iToWin"; Filename: "{app}\iToWin.exe"
Name: "{autodesktop}\iToWin"; Filename: "{app}\iToWin.exe"; Tasks: desktopicon

[Run]
; Lets the iPhone reach the Wi-Fi page (only while iToWin has it open)
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""iToWin by Civora"" dir=in action=allow program=""{app}\iToWin.exe"" enable=yes profile=private,public"; Flags: runhidden; StatusMsg: "Allowing Wi-Fi transfers..."
Filename: "{app}\iToWin.exe"; Description: "Open iToWin now"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""iToWin by Civora"""; Flags: runhidden; RunOnceId: "RemoveFirewallRule"

[Messages]
FinishedLabel=iToWin is ready.%n%nOne tip: for cable copying, Windows needs Apple's free iPhone driver. If you don't have it yet, install "Apple Devices" from the Microsoft Store. iToWin will remind you if it's missing.
