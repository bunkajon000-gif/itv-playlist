import os
import sys
from pathlib import Path

import requests

CHANNEL_ID = 161
CHANNEL_NAME = "Setanta Sports-1 HD"
SHOW_URL = "https://gw.itv.uz/api/v1/iptv/channels/show"
OUTPUT = Path("playlist.m3u")
TIMEOUT = 25


def make_headers():
    token = os.getenv("ITV_BEARER", "").strip()
    if not token:
        raise RuntimeError("ITV_BEARER GitHub Secret topilmadi.")

    # Secret ichiga tokenning o'zini kiriting; Bearer prefiksi avtomatik qo'shiladi.
    if token.lower().startswith("bearer "):
        token = token[7:].strip()

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json, text/plain, */*",
        "Origin": "https://itv.uz",
        "Referer": "https://itv.uz/",
        "User-Agent": "Mozilla/5.0",
        "Cache-Control": "no-cache",
    }

    # Faqat ITV hisobingiz haqiqatan talab qilsa, GitHub Secrets orqali beriladi.
    optional_headers = {
        "ITV_DEV_UID": "X-Itv-Dev-Uid",
        "ITV_SECURE_TOKEN": "X-Itv-Secure-Token",
        "ITV_ID": "X-Itv-Id",
    }
    for secret_name, header_name in optional_headers.items():
        value = os.getenv(secret_name, "").strip()
        if value:
            headers[header_name] = value

    return headers


def main():
    headers = make_headers()

    response = requests.get(
        SHOW_URL,
        headers=headers,
        params={"channelId": CHANNEL_ID, "videoFormat": "dash"},
        timeout=TIMEOUT,
    )
    response.raise_for_status()

    try:
        payload = response.json()
    except ValueError as exc:
        raise RuntimeError("ITV API JSON formatida javob qaytarmadi.") from exc

    if payload.get("message", "").lower() == "unauthorized action" or payload.get("code") != 200:
        raise RuntimeError(
            "ITV show API ruxsat bermadi. ITV_BEARER tokenini yangilang va "
            "brauzerdagi muvaffaqiyatli show so'rovi bilan solishtiring. "
            f"API javobi: {payload.get('message', payload.get('code'))}"
        )

    data = payload.get("data") or {}
    files = data.get("files") or {}
    stream_url = files.get("streamUrl")

    if not isinstance(stream_url, str) or not stream_url.startswith("https://"):
        raise RuntimeError("Setanta Sports-1 uchun streamUrl qaytmadi.")

    actual_title = data.get("channelTitle") or CHANNEL_NAME
    params = data.get("params") or {}
    quality = params.get("qualityLabel", "hd")

    if quality.lower() not in ("hd", "fhd", "1080p"):
        print(f"DIQQAT: API sifat maydoni: {quality}")

    poster = files.get("posterUrl") or ""
    m3u = (
        "#EXTM3U\n"
        f'#EXTINF:-1 tvg-id="{CHANNEL_ID}" tvg-name="{actual_title}" '
        f'tvg-logo="{poster}" group-title="ITV",{CHANNEL_NAME}\n'
        f"{stream_url}\n"
    )

    OUTPUT.write_text(m3u, encoding="utf-8")
    print(f"OK: {actual_title} ({quality}) playlist.m3u fayliga yozildi.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"FATAL: {error}", file=sys.stderr)
        sys.exit(1)
