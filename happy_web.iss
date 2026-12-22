; ============================================================
;  Installeur de HAPPY - version web (Python + interface Three.js)
;  Compile par build_web.bat (qui passe /DAppVersion=x.y.z).
;  Pour compiler a la main : ouvrir ce fichier dans Inno Setup, Ctrl+F9
;  (il faut d'abord avoir fabrique dist\HappyWeb avec build_web.bat).
;
;  MISE A JOUR D'UNE INSTALLATION EXISTANTE :
;  si tu veux que cet installeur REMPLACE ton Happy actuel (au lieu de s'installer
;  a cote), copie ici la ligne "AppId=" de ton ancien jarvis.iss ET le meme
;  DefaultDirName ; les Happy deja installes se mettront alors a jour tout seuls.
; ============================================================
#ifndef AppVersion
  #define AppVersion "10.1.0"
#endif

[Setup]
AppId={{5E371871-8351-4FE5-8089-09011911B4CF}
AppName=HAPPY
AppVersion={#AppVersion}
AppVerName=HAPPY {#AppVersion}
AppPublisher=Florian
DefaultDirName={localappdata}\Programs\HappyWeb
DefaultGroupName=HAPPY
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=installateur
OutputBaseFilename=Happy-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\HappyWeb.exe
CloseApplications=yes
RestartApplications=no
; prévient l'Explorateur à la fin de l'installation : il relit les icônes au lieu de garder l'ancien logo en cache
ChangesAssociations=yes
#ifexist "happy.ico"
SetupIconFile=happy.ico
#endif

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "desktopicon"; Description: "Creer un raccourci sur le Bureau"; GroupDescription: "Raccourcis :"

[Files]
; tout le dossier produit par PyInstaller (exe, web\, voix\, bibliotheques...)
Source: "dist\HappyWeb\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[InstallDelete]
; 6.5 : l'ancien executable (JarvisWeb.exe) est remplace par HappyWeb.exe ; on l'enleve pour ne pas laisser un HAPPY perime
Type: files; Name: "{app}\JarvisWeb.exe"
; et les raccourcis des anciens noms, qui pointaient vers lui
Type: files; Name: "{autoprograms}\JARVIS.lnk"
Type: files; Name: "{autodesktop}\JARVIS.lnk"
Type: files; Name: "{autoprograms}\KAIRO.lnk"
Type: files; Name: "{autodesktop}\KAIRO.lnk"

[Icons]
Name: "{autoprograms}\HAPPY"; Filename: "{app}\HappyWeb.exe"
Name: "{autodesktop}\HAPPY"; Filename: "{app}\HappyWeb.exe"; Tasks: desktopicon

[Run]
; actualise le cache d'icônes de Windows (nouveau logo visible tout de suite sur le bureau et la barre des tâches)
Filename: "{sys}\ie4uinit.exe"; Parameters: "-show"; Flags: runhidden waituntilterminated skipifdoesntexist; StatusMsg: "Actualisation des icones..."
; installation normale : case « Lancer H.A.P.P.Y. » a la fin
Filename: "{app}\HappyWeb.exe"; Description: "Lancer HAPPY"; Flags: nowait postinstall skipifsilent
; mise a jour automatique depuis HAPPY (installeur lance en silencieux) : on le relance tout seul
Filename: "{app}\HappyWeb.exe"; Flags: nowait; Check: WizardSilent

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/F /IM HappyWeb.exe /IM JarvisWeb.exe"; Flags: runhidden; RunOnceId: "ArretJarvis"

[Code]
// HAPPY peut vivre cache dans la barre des taches (aucune fenetre) : le Gestionnaire de redemarrage
// ne le ferme alors pas toujours. On l'arrete proprement avant de copier les fichiers, sinon
// l'exe serait verrouille et la mise a jour echouerait.
procedure ArreterJarvis();
var
  Code: Integer;
begin
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM HappyWeb.exe /IM JarvisWeb.exe', '', SW_HIDE, ewWaitUntilTerminated, Code);   // 6.5 : l'ancien nom aussi
  Sleep(600);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  ArreterJarvis();
  Result := '';
end;

// A la desinstallation : retire aussi le demarrage automatique avec Windows (reglage de HAPPY).
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
    RegDeleteValue(HKEY_CURRENT_USER, 'Software\Microsoft\Windows\CurrentVersion\Run', 'HAPPY');
end;
