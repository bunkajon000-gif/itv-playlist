import os
import sys
import time
from pathlib import Path

import requests

CHANNEL_ID = 161
CHANNEL_NAME = "Setanta Sports-1 HD"
SHOW_URL = "https://gw.itv.uz/api/v1/iptv/channels/show"
OUTPUT = Path("playlist.m3u")
TIMEOUT = 25


def secret(name, required=False):
    value = os.getenv(name, "").strip()
    if required and not value:
        raise RuntimeError(f"{name} GitHub Secret topilmadi.")
    return value


def make_headers():
    token = secret("ITV_BEARER", required=True)
    if token.lower().startswith("bearer "):
        token = token[7:].strip()

    dev_uid = secret("ITV_DEV_UID", required=True)
    secure_token = secret("ITV_SECURE_TOKEN", required=True)
    itv_id = secret("ITV_ID", required=True)

    # Request-time header is generated for each run, in Unix milliseconds.
    request_time = str(int(time.time() * 1000))

    return {
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "ru-RU,ru;q=0.9,uz-UZ;q=0.8,uz;q=0.7,en-US;q=0.6,en;q=0.5",
        "Authorization": f"Bearer {token}",
        "Cache-Control": "no-cache",
        "Origin": "https://itv.uz",
        "Pragma": "no-cache",
        "Referer": "https://itv.uz/",
        "User-Agent": (
            "Mozilla/5.0 (Linux; Android 16; Pixel 10) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/158.0.0.0 Mobile Safari/537.36"
        ),
        "x-itv-app-language": os.getenv("ITV_APP_LANGUAGE", "uz"),
        "x-itv-app-version": os.getenv("ITV_APP_VERSION", "1.52.1"),
        "x-itv-dev-brand": os.getenv("ITV_DEV_BRAND", "Chrome"),
        "x-itv-dev-model": os.getenv("ITV_DEV_MODEL", "158"),
        "x-itv-dev-os": os.getenv("ITV_DEV_OS", "Android"),
        "x-itv-dev-os-version": os.getenv("ITV_DEV_OS_VERSION", "16"),
        "x-itv-dev-type": os.getenv("ITV_DEV_TYPE", "web"),
        "x-itv-dev-uid": dev_uid,
        "x-itv-id": itv_id,
        "x-itv-request-time": request_time,
        "x-itv-secure-token": secure_token,
    }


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

    message = str(payload.get("message", ""))
    if payload.get("code") != 200 or message.lower() == "unauthorized action":
        raise RuntimeError(
            "ITV show API ruxsat bermadi. Yangi token va qurilma Secret'larini "
            "tekshiring; GitHub Actions IP/qurilma cheklovi ham bo'lishi mumkin. "
            f"API javobi: {message or payload.get('code')}"
        )

    data = payload.get("data") or {}
    files = data.get("files") or {}
    stream_url = files.get("streamUrl")
    if not isinstance(stream_url, str) or not stream_url.startswith("https://"):
        raise RuntimeError("Setanta Sports-1 uchun streamUrl qaytmadi.")

    actual_title = data.get("channelTitle") or CHANNEL_NAME
    quality = str((data.get("params") or {}).get("qualityLabel") or "unknown")
    poster = files.get("posterUrl") or ""

    # Quote-safe M3U metadata.
    actual_title = actual_title.replace('"', "'").replace("\r", " ").replace("\n", " ")
    poster = poster.replace('"', "%22").replace("\r", "").replace("\n", "")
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
