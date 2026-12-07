r"""Construction de l'EXE portable de Zoom Auto Recorder (KamelRec).

Remplace l'ancienne commande PyInstaller de ``build.bat`` et s'en charge :

* installation des dépendances (sautable avec ``--no-deps``) ;
* détection des modules optionnels de la cascade d'enregistrement interne
  (``mss``, ``sounddevice``, ``cv2``, ``numpy``, ``imageio_ffmpeg``) :
  si présents sur la machine de build, ils sont embarqués dans l'EXE ;
  sinon l'application reste fonctionnelle sans eux (message d'avertissement
  à l'enregistrement) ;
* copie des binaires portables à côté de l'EXE quand ils sont fournis
  (``KamelRec-1.0.0-Portable.exe`` / ``KamelRec.exe`` et ``ffmpeg.exe``) ;
* création des dossiers ``dist\data`` et ``dist\logs``.

Résultat : ``dist\ZoomAutoRecorder.exe`` (single-file, sans console).
"""
from __future__ import annotations

import argparse
import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
EXE_NAME = "ZoomAutoRecorder"
EXE_PATH = DIST / f"{EXE_NAME}.exe"

# Modules optionnels de la cascade d'enregistrement (importés paresseusement
# dans src/automation.py). Les drapeaux PyInstaller ne s'appliquent que si le
# module est réellement installé sur la machine de build.
OPTIONAL_PACKAGES: dict[str, list[str]] = {
    "mss": ["--hidden-import", "mss"],
    "sounddevice": ["--collect-all", "sounddevice"],  # DLL PortAudio
    "cv2": ["--collect-all", "cv2"],                  # extensions + données
    "numpy": ["--collect-all", "numpy"],
    "imageio_ffmpeg": ["--collect-all", "imageio_ffmpeg"],  # binaire statique
}


def _is_importable(module: str) -> bool:
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ModuleNotFoundError, ValueError):
        return False


def _install_dependencies() -> None:
    subprocess.run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"],
                   cwd=ROOT, check=True)
    subprocess.run([sys.executable, "-m", "pip", "install", "pyinstaller"],
                   cwd=ROOT, check=True)


def _pyinstaller_args() -> list[str]:
    args = [
        "--onefile",
        "--windowed",          # pas de console (logs → fichiers)
        "--name", EXE_NAME,
        "--clean",
        "--noconfirm",
        "--distpath", str(DIST),
        "--workpath", str(ROOT / "build"),
        "main.py",
    ]
    for module, flags in OPTIONAL_PACKAGES.items():
        if _is_importable(module):
            print(f"[build] optionnel : {module} installé → embarqué.")
            args += flags
        else:
            print(f"[build] optionnel : {module} absent → non embarqué "
                  "(cascade d'enregistrement interne limitée).")
    return args


def _copy_portable_assets() -> None:
    for name in ("KamelRec-1.0.0-Portable.exe", "KamelRec.exe"):
        src = ROOT / name
        if src.exists():
            shutil.copy2(src, DIST / name)
            print(f"[build] {name} copié à côté de l'EXE.")
        else:
            print(f"[build] {name} introuvable à la racine du projet "
                  "(moteur KamelRec indisponible dans le build — normal si "
                  "le Game Bar est utilisé).")
    src = ROOT / "ffmpeg.exe"
    if src.exists():
        shutil.copy2(src, DIST / "ffmpeg.exe")
        print("[build] ffmpeg.exe copié à côté de l'EXE (fusion audio/vidéo portable).")
    elif _is_importable("imageio_ffmpeg"):
        print("[build] ffmpeg portable non fourni, mais le binaire statique "
              "imageio_ffmpeg est embarqué.")
    else:
        print("[build] ffmpeg : ni binaire fourni ni imageio_ffmpeg installé — "
              "la fusion audio/vidéo utilisera un ffmpeg du système s'il existe.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build PyInstaller de Zoom Auto Recorder.")
    parser.add_argument("--no-deps", action="store_true",
                        help="Ne pas (ré)installer les dépendances (Python de build déjà prêt).")
    args = parser.parse_args()

    if not args.no_deps:
        _install_dependencies()

    print("[build] lancer PyInstaller…")
    cmd = [sys.executable, "-m", "PyInstaller", *_pyinstaller_args()]
    subprocess.run(cmd, cwd=ROOT, check=True)

    (DIST / "data").mkdir(exist_ok=True)
    (DIST / "logs").mkdir(exist_ok=True)
    _copy_portable_assets()

    if not EXE_PATH.exists():
        print(f"[build] ÉCHEC : {EXE_PATH} introuvable.", file=sys.stderr)
        return 1
    size_mb = EXE_PATH.stat().st_size / (1024 * 1024)
    print(f"[build] OK : {EXE_PATH} ({size_mb:.0f} Mo).")
    print("[build] Pour un bundle complet : placez KamelRec-1.0.0-Portable.exe "
          "et/ou ffmpeg.exe à la racine du projet avant de relancer ce script.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
