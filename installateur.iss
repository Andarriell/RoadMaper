; Fabrique dist\RoadMaper-Installation-x.y.z.exe à partir de dist\RoadMaper.
; Lancé par construire_logiciel.bat, qui donne le numéro de version.

#ifndef Version
  #define Version ""
#endif
#if Version == ""
  #error Lance construire_logiciel.bat : il fournit le numéro de version.
#endif

[Setup]
; Identifie RoadMaper d'une version à l'autre : ne jamais le changer.
AppId={{6E0B7C52-1B7D-4C0E-9C35-8F1A52D3B7A4}
AppName=RoadMaper
AppVersion={#Version}
AppVerName=RoadMaper {#Version}
AppPublisher=Andarriell
AppPublisherURL=https://github.com/Andarriell/RoadMaper
AppSupportURL=https://github.com/Andarriell/RoadMaper/issues
VersionInfoVersion={#Version}
; Pour ce compte Windows seulement : aucun mot de passe administrateur demandé.
PrivilegesRequired=lowest
DefaultDirName={autopf}\RoadMaper
DisableProgramGroupPage=yes
DisableWelcomePage=no
; Posé par logiciel.py tant que la fenêtre est ouverte.
AppMutex=RoadMaper-ouvert
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=dist
OutputBaseFilename=RoadMaper-Installation-{#Version}
SetupIconFile=dashboard\static\roadmaper.ico
UninstallDisplayIcon={app}\RoadMaper.exe
UninstallDisplayName=RoadMaper
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes

[Languages]
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "bureau"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; Les fichiers d'une ancienne version qui n'existent plus dans la nouvelle.
; Les données du streamer sont ailleurs, dans %APPDATA%\RoadMaper.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "dist\RoadMaper\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\RoadMaper"; Filename: "{app}\RoadMaper.exe"
Name: "{autodesktop}\RoadMaper"; Filename: "{app}\RoadMaper.exe"; Tasks: bureau

[Run]
Filename: "{app}\RoadMaper.exe"; Description: "{cm:LaunchProgram,RoadMaper}"; Flags: nowait postinstall skipifsilent
; Après une mise à jour demandée depuis le logiciel, on le rouvre sans rien demander.
Filename: "{app}\RoadMaper.exe"; Flags: nowait; Check: MiseAJour

[Code]
function MiseAJour: Boolean;
begin
  Result := ExpandConstant('{param:MISEAJOUR|0}') = '1';
end;

{ RoadMaper lance l'installateur juste avant de se terminer : on lui laisse le temps
  de rendre ses fichiers, sinon AppMutex demanderait de le fermer à la main. }
function InitializeSetup: Boolean;
var
  Essais: Integer;
begin
  Essais := 0;
  while MiseAJour and CheckForMutexes('RoadMaper-ouvert') and (Essais < 100) do begin
    Sleep(200);
    Essais := Essais + 1;
  end;
  Result := True;
end;

[Messages]
fr.WelcomeLabel2=[name/ver] va être installé sur ce PC.%n%nTes fiches, tes réglages et ta connexion Twitch ne sont pas touchés par une mise à jour.
fr.ConfirmUninstall=Désinstaller %1 ?%n%nTes fiches et tes réglages restent sur ce PC, dans AppData\Roaming\RoadMaper. Efface ce dossier si tu n'en veux plus.
