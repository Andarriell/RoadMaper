"""
Images et sons ajoutés par le streamer, rangés dans userdata/medias.

Le type est lu dans les premiers octets : l'extension ne prouve rien. Le SVG est
exclu, il peut contenir du script.
"""

import os
import re

from modules.errors import UserError
from modules.paths import MEDIA_DIR
from modules.run_model import slugify

MAX_SIZE = 10 * 1024 * 1024
IMAGE_TYPES = {"png": "image/png", "jpg": "image/jpeg", "gif": "image/gif", "webp": "image/webp"}
SOUND_TYPES = {"mp3": "audio/mpeg", "ogg": "audio/ogg", "wav": "audio/wav"}

_NAME = re.compile(r"[a-z0-9_]{1,60}\.([a-z0-9]{3,4})")
_SIGNATURES = ((b"\x89PNG\r\n\x1a\n", "png"), (b"\xff\xd8\xff", "jpg"), (b"GIF87a", "gif"), (b"GIF89a", "gif"),
               (b"ID3", "mp3"), (b"OggS", "ogg"))
# Windows ne permet pas de créer un fichier qui porte ces noms, même avec une extension.
_RESERVED = re.compile(r"con|prn|aux|nul|com\d|lpt\d")


def file_type(content: bytes) -> str | None:
    """Extension qui correspond au contenu, ou None si le format n'est pas accepté."""
    if content[:4] == b"RIFF":
        return {b"WEBP": "webp", b"WAVE": "wav"}.get(content[8:12])
    # MP3 sans étiquette : il commence par onze bits à 1, puis « couche III ».
    if len(content) > 1 and content[0] == 0xFF and content[1] & 0xE6 == 0xE2:
        return "mp3"
    return next((ext for magic, ext in _SIGNATURES if content.startswith(magic)), None)


def _extension(name) -> str:
    match = _NAME.fullmatch(name) if isinstance(name, str) else None
    return match[1] if match else ""


def is_image(name) -> bool:
    """Empêche aussi la traversée de répertoire : aucun séparateur n'est possible."""
    return _extension(name) in IMAGE_TYPES


def is_sound(name) -> bool:
    return _extension(name) in SOUND_TYPES


def mimetype(name: str) -> str:
    # Pas celui deviné par Python : sous Windows il vient du registre, qu'un autre
    # logiciel a pu modifier.
    return {**IMAGE_TYPES, **SOUND_TYPES}[_extension(name)]


def list_files() -> dict:
    names = sorted(os.listdir(MEDIA_DIR)) if os.path.isdir(MEDIA_DIR) else []
    return {"images": [n for n in names if is_image(n)], "sounds": [n for n in names if is_sound(n)]}


def save(original_name: str, content: bytes, kind: str) -> str:
    """Range le fichier sous un nom proche du sien, sans jamais en remplacer un
    autre, et renvoie ce nom. kind : « image » ou « son »."""
    if len(content) > MAX_SIZE:
        raise UserError(f"Fichier trop lourd : {MAX_SIZE // 1024 // 1024} Mo maximum.")
    ext = file_type(content)
    if kind == "image" and ext not in IMAGE_TYPES:
        raise UserError("Choisis une image PNG, JPG, GIF ou WebP.")
    if kind == "son" and ext not in SOUND_TYPES:
        raise UserError("Choisis un son MP3, OGG ou WAV.")
    base = slugify(os.path.splitext(original_name or "")[0]) or kind
    if _RESERVED.fullmatch(base):
        base = f"{kind}_{base}"
    os.makedirs(MEDIA_DIR, exist_ok=True)
    n = 1
    while True:
        name = f"{base}{f'_{n}' if n > 1 else ''}.{ext}"
        try:
            with open(os.path.join(MEDIA_DIR, name), "xb") as f:
                f.write(content)
            return name
        except FileExistsError:
            n += 1


def delete(name: str):
    if not (is_image(name) or is_sound(name)):
        raise UserError("Fichier inconnu.", 404)
    try:
        os.remove(os.path.join(MEDIA_DIR, name))
    except FileNotFoundError:
        pass  # déjà effacé à la main : le résultat est le même
    except PermissionError as e:
        raise UserError("Ce fichier est en train d'être lu. Réessaie dans quelques secondes.") from e
