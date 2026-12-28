# Fabrique dist/RoadMaper/RoadMaper.exe : voir construire_logiciel.bat.
# Un dossier plutôt qu'un fichier unique : le démarrage est plus rapide, et un
# fichier unique, qui se décompresse à chaque lancement, inquiète les antivirus.

import re

from PyInstaller.utils.win32 import versioninfo as vi

with open("modules/version.py", encoding="utf-8") as f:
    version = re.search(r'^VERSION = "(\d+\.\d+\.\d+)"$', f.read(), re.M).group(1)
numbers = (*map(int, version.split(".")), 0)
# Ce que Windows affiche dans les propriétés du fichier et le gestionnaire des tâches.
properties = vi.VSVersionInfo(
    ffi=vi.FixedFileInfo(filevers=numbers, prodvers=numbers),
    kids=[
        vi.StringFileInfo([vi.StringTable("040c04b0", [
            vi.StringStruct("CompanyName", "Andarriell"),
            vi.StringStruct("FileDescription", "RoadMaper"),
            vi.StringStruct("FileVersion", version),
            vi.StringStruct("LegalCopyright", "Licence MIT"),
            vi.StringStruct("OriginalFilename", "RoadMaper.exe"),
            vi.StringStruct("ProductName", "RoadMaper"),
            vi.StringStruct("ProductVersion", version),
        ])]),
        vi.VarFileInfo([vi.VarStruct("Translation", [0x040C, 1200])]),
    ],
)

a = Analysis(
    ["logiciel.py"],
    datas=[("dashboard/templates", "dashboard/templates"), ("dashboard/static", "dashboard/static")],
    excludes=["tkinter", "pytest"],
)
exe = EXE(
    PYZ(a.pure), a.scripts, exclude_binaries=True,
    name="RoadMaper", icon="dashboard/static/roadmaper.ico", version=properties, console=False, upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="RoadMaper", upx=False)
