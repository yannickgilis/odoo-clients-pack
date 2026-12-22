"""Télécharge la dernière version du pack et lance son installateur. Clients, clés et règles sont conservés."""

import hashlib
import json
import os
import ssl
import subprocess
import sys
import tempfile
import tkinter as tk
import urllib.request
import zipfile
from pathlib import Path
from tkinter import messagebox

import certifi

ICI = Path(__file__).resolve().parent
MAX = 20 * 1024 * 1024


def _telecharger(url: str) -> bytes:
    ctx = ssl.create_default_context()
    ctx.load_verify_locations(certifi.where())
    with urllib.request.urlopen(url, timeout=30, context=ctx) as r:
        if not r.geturl().startswith("https://"):
            raise ValueError("adresse non sécurisée")
        d = r.read(MAX + 1)
    if len(d) > MAX:
        raise ValueError("fichier trop lourd")
    return d


def _numero(v: str) -> tuple:
    return tuple(int(x) for x in v.strip().split("."))


def nouvelle_version(base: str) -> dict | None:
    """version.json en ligne : {"version": "2.1.0", "sha256": "…"}"""
    v = json.loads(_telecharger(f"{base}/version.json"))
    return v if _numero(v["version"]) > _numero((ICI / "version.txt").read_text()) else None


def preparer(base: str, v: dict) -> Path:
    zip_ = _telecharger(f"{base}/Pack-Odoo-clients.zip")
    if hashlib.sha256(zip_).hexdigest() != v["sha256"]:
        raise ValueError("fichier incomplet ou modifié")
    d = Path(tempfile.mkdtemp(prefix="compta-clients-"))
    (d / "pack.zip").write_bytes(zip_)
    with zipfile.ZipFile(d / "pack.zip") as z:
        z.extractall(d / "pack")
    return d / "pack"


def main():
    r = tk.Tk()
    r.withdraw()
    base = (ICI / "adresse_maj.txt").read_text(encoding="utf-8").strip().rstrip("/")
    if not base.startswith("https://"):
        messagebox.showinfo("Mise à jour", "Les mises à jour en ligne ne sont pas encore activées.")
        return
    try:
        v = nouvelle_version(base)
        if not v:
            messagebox.showinfo("Mise à jour", "La dernière version est déjà installée.")
            return
        if not messagebox.askokcancel("Mise à jour", f"Version {v['version']} disponible.\n\n"
                                      "Quitter complètement Claude, puis cliquer sur OK.\n"
                                      "Les clients, les clés et les règles sont conservés."):
            return
        pack = preparer(base, v)
        if sys.platform == "win32":
            subprocess.Popen(["cmd.exe", "/c", str(pack / "Installer (Windows).cmd")],
                             creationflags=subprocess.CREATE_NEW_CONSOLE)
        else:
            script = pack / "Installer (Mac).command"
            os.chmod(script, 0o755)
            subprocess.Popen(["open", str(script)])
    except Exception as e:
        messagebox.showerror("Mise à jour impossible", f"{type(e).__name__} : {e}")


if __name__ == "__main__":
    main()
