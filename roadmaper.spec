# Fabrique dist/RoadMaper/RoadMaper.exe : voir construire_logiciel.bat.
# Un dossier plutôt qu'un fichier unique : le démarrage est plus rapide, et un
# fichier unique, qui se décompresse à chaque lancement, inquiète les antivirus.

a = Analysis(
    ["logiciel.py"],
    datas=[("dashboard/templates", "dashboard/templates"), ("dashboard/static", "dashboard/static")],
    excludes=["tkinter", "pytest"],
)
exe = EXE(
    PYZ(a.pure), a.scripts, exclude_binaries=True,
    name="RoadMaper", icon="dashboard/static/roadmaper.ico", console=False, upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="RoadMaper", upx=False)
