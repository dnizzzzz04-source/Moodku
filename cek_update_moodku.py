#!/usr/bin/env python3
"""Cek update MoodKu di GitHub Releases, tampilkan changelog, lalu unduh APK-nya."""
import argparse
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request

REPO = "dnizzzzz04-source/Moodku"
API = f"https://api.github.com/repos/{REPO}/releases?per_page=50"
STATE = os.path.join(os.path.expanduser("~"), ".moodku_versi.json")


def angka(teks):
    """'v8.2' -> (8, 2, 0). None kalau tidak ada nomor versi."""
    m = re.search(r"\d+(\.\d+)*", teks or "")
    if not m:
        return None
    n = [int(x) for x in m.group().split(".")]
    return tuple(n + [0] * (4 - len(n)))


def buka(url):
    req = urllib.request.Request(url, headers={"User-Agent": "MoodKu-updater"})
    return urllib.request.urlopen(req, timeout=20)


def ambil_rilis():
    with buka(API) as r:
        return json.load(r)


def cari_baru(rilis, sekarang, pra_rilis=False):
    """Daftar (versi, rilis, apk) yang lebih baru, terbaru di depan."""
    hasil = []
    for x in rilis:
        if x.get("draft") or (x.get("prerelease") and not pra_rilis):
            continue
        v = angka(x.get("tag_name"))
        apk = next((a for a in x.get("assets", []) if a["name"].lower().endswith(".apk")), None)
        if v and apk and v > sekarang:
            hasil.append((v, x, apk))
    return sorted(hasil, key=lambda t: t[0], reverse=True)


def baca_versi():
    try:
        with open(STATE, encoding="utf-8") as f:
            return json.load(f)["versi"]
    except (OSError, ValueError, KeyError):
        return None


def simpan_versi(versi):
    try:
        with open(STATE, "w", encoding="utf-8") as f:
            json.dump({"versi": versi}, f)
    except OSError as e:
        print(f"Versi tidak bisa dicatat: {e}")


def unduh(apk, folder):
    os.makedirs(folder, exist_ok=True)
    nama, ext = os.path.splitext(os.path.basename(apk["name"]))
    versi = apk.get("versi", "")
    tujuan = os.path.join(folder, f"{nama}-{versi}{ext}")
    sementara = tujuan + ".part"
    sha = hashlib.sha256()
    total, selesai = apk.get("size", 0), 0
    try:
        with buka(apk["browser_download_url"]) as r, open(sementara, "wb") as f:
            while True:
                potongan = r.read(65536)
                if not potongan:
                    break
                f.write(potongan)
                sha.update(potongan)
                selesai += len(potongan)
                if total:
                    print(f"\rMengunduh... {selesai * 100 // total}%", end="", flush=True)
        print()
        if total and selesai != total:
            raise OSError("unduhan tidak lengkap")
        digest = apk.get("digest") or ""
        if digest.startswith("sha256:") and digest[7:] != sha.hexdigest():
            raise OSError("checksum tidak cocok, file dibuang")
        os.replace(sementara, tujuan)
    finally:
        if os.path.exists(sementara):
            os.remove(sementara)
    return tujuan


def main():
    p = argparse.ArgumentParser(description="Cek dan unduh update MoodKu")
    p.add_argument("--versi", help="versi yang terpasang, misalnya 8.2")
    p.add_argument("--folder", default=".", help="folder tempat menyimpan APK")
    p.add_argument("--pra-rilis", action="store_true", help="ikutkan Pre-release")
    arg = p.parse_args()

    teks = arg.versi or baca_versi() or input("Versi MoodKu yang terpasang (contoh 8.2): ").strip()
    sekarang = angka(teks)
    if not sekarang:
        sys.exit("Nomor versi tidak dikenali.")

    print(f"Versi kamu: {teks}\nMengecek update...")
    try:
        baru = cari_baru(ambil_rilis(), sekarang, arg.pra_rilis)
    except (urllib.error.URLError, OSError, ValueError) as e:
        sys.exit(f"Gagal mengecek update: {e}")
    if not baru:
        simpan_versi(teks)
        print("Tidak ada versi yang lebih baru.")
        return

    _, rilis, apk = baru[0]
    tag = rilis["tag_name"]
    print(f"\nVersi baru tersedia: {tag}\n\n=== CHANGELOG ===")
    # Tampilkan semua catatan dari versi setelah yang terpasang
    for _, x, _ in baru:
        print(f"\n[{x['tag_name']}]")
        print((x.get("body") or "").strip() or "(Tidak ada catatan perubahan)")

    if input(f"\nUnduh {tag}? (y/n): ").strip().lower() != "y":
        print("Dibatalkan.")
        return
    try:
        lokasi = unduh(dict(apk, versi=tag), arg.folder)
    except (urllib.error.URLError, OSError) as e:
        sys.exit(f"\nGagal mengunduh: {e}")
    print(f"Tersimpan di: {os.path.abspath(lokasi)}")
    print("Buka file APK itu di HP untuk memasangnya.")
    if input("Sudah dipasang? (y/n): ").strip().lower() == "y":
        simpan_versi(tag)


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nDibatalkan.")
