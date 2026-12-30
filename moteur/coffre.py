"""Chiffrement AES-256-GCM ; le navigateur déchiffre avec le même mot de passe."""
import base64
import json
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

TOURS = 600_000


def cle(mdp, sel):
    return PBKDF2HMAC(SHA256(), 32, sel, TOURS).derive(mdp.encode())


def chiffrer(objet, mdp, sel_b64):
    if len(mdp) < 16:
        raise SystemExit("MOT_DE_PASSE : 16 caractères minimum (le fichier chiffré est public)")
    sel, iv = base64.b64decode(sel_b64), os.urandom(12)
    c = AESGCM(cle(mdp, sel)).encrypt(iv, json.dumps(objet, ensure_ascii=False, allow_nan=False).encode(), None)
    b = lambda x: base64.b64encode(x).decode()
    return {"v": 1, "tours": TOURS, "sel": sel_b64, "iv": b(iv), "donnees": b(c)}
