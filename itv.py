import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

BASE = "https://gw.itv.uz/api/v1/iptv/channels"
CATALOG_URL = f"{BASE}/get-list"
SHOW_URL = f"{BASE}/show"
OUTPUT = Path("playlist.m3u")
TIMEOUT = 25
MAX_WORKERS = 5


def build_headers():
    token = os.getenv("ITV_BEARER", "").strip()
    if not token:
        raise RuntimeError("ITV_BEARER GitHub Secret kiritilmagan.")

    if token.lower().startswith("bearer "):
        token = token[7:].strip()

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json, text/plain, */*",
        "Origin": "https://itv.uz",
        "Referer": "https://itv.uz/",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/128 Safari/537.36",
        "Cache-Control": "no-cache",
    }

    # These headers are optional in case this ITV account/session uses them.
    for env_name, header_name in (
        ("ITV_DEV_UID", "X-Itv-Dev-Uid"),
        ("ITV_SECURE_TOKEN", "X-Itv-Secure-Token"),
        ("ITV_ID", "X-Itv-Id"),
    ):
        value = os.getenv(env_name, "").strip()
        if value:
            headers[header_name] = value

    return headers


def get_json(url, headers, params=None):
    response = requests.get(url, headers=headers, params=params, timeout=TIMEOUT)
    response.raise_for_status()
    try:
        payload = response.json()
    except ValueError as exc:
        raise RuntimeError(f"API JSON qaytarmadi: {response.url}") from exc

    if isinstance(payload, dict) and payload.get("message") == "Unauthorized action":
        raise RuntimeError("ITV API Unauthorized action: Bearer token yoki hisob ruxsati yaroqsiz.")
    return payload


def get_catalog(headers):
    payload = get_json(
        CATALOG_URL,
        headers,
        params={"categoryId": 1, "itemsPerPage": 0, "moduleId": 1},
    )

    if not isinstance(payload, dict) or payload.get("code") != 200:
        raise RuntimeError(f"ITV katalog API xatosi: {payload}")

    channels = payload.get("data")
    if not isinstance(channels, list) or not channels:
        raise RuntimeError("get-list javobida data kanal ro'yxati topilmadi.")

    total = (payload.get("meta") or {}).get("totalItems")
    print(f"Katalog: {len(channels)} ta kanal; API totalItems={total}")
    return [item for item in channels if isinstance(item, dict) and item.get("channelId")]


def clean(value):
    return re.sub(r'[\r\n"]+', " ", str(value or "")).strip()


def get_one_stream(channel, headers):
    channel_id = channel.get("channelId")
    title = channel.get("channelTitle") or f"ITV {channel_id}"
    try:
        payload = get_json(
            SHOW_URL,
            headers,
            params={"channelId": channel_id, "videoFormat": "dash"},
        )
        if not isinstance(payload, dict) or payload.get("code") != 200:
            return None, f"[SKIP] {title}: API code={payload.get('code') if isinstance(payload, dict) else 'invalid'}"

        data = payload.get("data") or {}
        files = data.get("files") or {}
        stream = files.get("streamUrl")
        if not isinstance(stream, str) or not stream.startswith(("https://", "http://")):
            status = payload.get("subscription_status") or data.get("subscription_status") or "stream yo'q/ruxsat yo'q"
            return None, f"[SKIP] {title}: {status}"

        poster = files.get("posterUrl") or (channel.get("files") or {}).get("posterUrl") or ""
        quality = (data.get("params") or {}).get("qualityLabel") or (channel.get("params") or {}).get("qualityLabel") or ""
        group = "ITV"
        attrs = (
            f'tvg-id="{clean(channel_id)}" '
            f'tvg-name="{clean(title)}" '
            f'tvg-logo="{clean(poster)}" '
            f'group-title="{group}"'
        )
        if quality:
            attrs += f' quality="{clean(quality)}"'

        return (f"#EXTINF:-1 {attrs},{clean(title)}\n{stream}", f"[OK] {title}")
    except requests.RequestException as exc:
        return None, f"[ERROR] {title}: HTTP {exc}"
    except Exception as exc:
        return None, f"[ERROR] {title}: {exc}"


def main():
    headers = build_headers()
    channels = get_catalog(headers)

    # Keep each channel only once by channelId.
    unique = {}
    for channel in channels:
        unique[str(channel["channelId"])] = channel
    channels = list(unique.values())

    entries_by_id = {}
    messages = []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        future_to_channel = {
            pool.submit(get_one_stream, channel, headers): channel
            for channel in channels
        }
        for future in as_completed(future_to_channel):
            channel = future_to_channel[future]
            entry, message = future.result()
            messages.append(message)
            if entry:
                entries_by_id[str(channel["channelId"])] = entry

    for message in messages:
        print(message)

    # Preserve the catalog's original channel order in the M3U.
    entries = [
        entries_by_id[str(channel["channelId"])]
        for channel in channels
        if str(channel["channelId"]) in entries_by_id
    ]

    if not entries:
        raise RuntimeError(
            f"{len(channels)} ta kanal tekshirildi, lekin birorta ham ruxsatli DASH oqimi olinmadi. "
            "Eski playlist o'chirilmadi. ITV tokeni va obunani tekshiring."
        )

    # Stable ordering by the catalog's original order.
    order = {str(ch["channelId"]): i for i, ch in enumerate(channels)}
    # Entries contain channel title but not id in an easy field, so retain the collected successful entries as-is.
    OUTPUT.write_text("#EXTM3U\n" + "\n".join(entries) + "\n", encoding="utf-8")
    print(f"\nTayyor: {len(entries)} ta ishlaydigan kanal / {len(channels)} ta katalog kanali.")
    print(f"Playlist yozildi: {OUTPUT}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"FATAL: {exc}", file=sys.stderr)
        sys.exit(1)
