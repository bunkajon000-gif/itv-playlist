import json
import os
import re
import sys
from pathlib import Path
from typing import Any

import requests

SHOW_URL = "https://gw.itv.uz/api/v1/iptv/channels/show"
OUTPUT = Path("playlist.m3u")
TIMEOUT = 25


def required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"GitHub Secret yetishmaydi: {name}")
    return value


def api_headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer " + required("ITV_BEARER").removeprefix("Bearer ").strip(),
        "X-Itv-Dev-Uid": required("ITV_DEV_UID"),
        "X-Itv-Secure-Token": required("ITV_SECURE_TOKEN"),
        "X-Itv-Id": required("ITV_ID"),
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0 ITV-Playlist-GitHubActions/1.0",
    }


def get_json(url: str, headers: dict[str, str], params: dict | None = None) -> Any:
    response = requests.get(url, headers=headers, params=params, timeout=TIMEOUT)
    response.raise_for_status()
    try:
        return response.json()
    except ValueError as exc:
        raise RuntimeError(f"API JSON qaytarmadi: {url}") from exc


def unwrap_list(payload: Any) -> list[dict]:
    """Catalog JSON ichidan kanal obyektlari ro'yxatini topadi."""
    if isinstance(payload, list):
        return [x for x in payload if isinstance(x, dict)]
    if not isinstance(payload, dict):
        return []

    for key in ("channels", "items", "results", "list"):
        value = payload.get(key)
        if isinstance(value, list):
            return [x for x in value if isinstance(x, dict)]

    data = payload.get("data")
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]
    if isinstance(data, dict):
        for key in ("channels", "items", "results", "list"):
            value = data.get(key)
            if isinstance(value, list):
                return [x for x in value if isinstance(x, dict)]
    return []


def channel_id(channel: dict) -> str:
    value = channel.get("id") or channel.get("channelId") or channel.get("channel_id")
    return str(value).strip() if value is not None else ""


def channel_name(channel: dict) -> str:
    return str(channel.get("name") or channel.get("title") or channel.get("channelName") or channel_id(channel))


def find_stream(payload: Any) -> str:
    """Faqat API javobida aniq streamUrl topilsa qaytaradi."""
    if isinstance(payload, dict):
        files = payload.get("files")
        if isinstance(files, dict):
            for key in ("streamUrl", "hlsUrl", "m3u8"):
                value = files.get(key)
                if isinstance(value, str) and value.startswith(("https://", "http://")):
                    return value

        data = payload.get("data")
        if isinstance(data, dict):
            found = find_stream(data)
            if found:
                return found

        for key in ("streamUrl", "hlsUrl", "m3u8"):
            value = payload.get(key)
            if isinstance(value, str) and value.startswith(("https://", "http://")):
                return value

    return ""


def safe_attr(value: str) -> str:
    return re.sub(r'[\r\n"]+', " ", str(value)).strip()


def main() -> None:
    headers = api_headers()
    catalog_url = required("ITV_CHANNELS_URL")
    catalog = get_json(catalog_url, headers)
    channels = unwrap_list(catalog)

    if not channels:
        raise RuntimeError(
            "ITV_CHANNELS_URL javobidan kanal ro'yxati topilmadi. "
            "Katalog API JSON tuzilmasini tekshiring."
        )

    # Takroriy ID'larni olib tashlash.
    unique: dict[str, dict] = {}
    for item in channels:
        cid = channel_id(item)
        if cid:
            unique[cid] = item

    lines = ["#EXTM3U"]
    success = 0
    denied = 0

    for cid, item in unique.items():
        name = channel_name(item)
        try:
            payload = get_json(
                SHOW_URL,
                headers,
                params={"channelId": cid, "videoFormat": "hls"},
            )
            stream = find_stream(payload)
            if not stream:
                denied += 1
                print(f"[SKIP] {name} ({cid}): streamUrl topilmadi yoki API ruxsat bermadi")
                continue

            logo = item.get("logo") or item.get("image") or item.get("icon") or ""
            group = item.get("category") or item.get("group") or "ITV"
            attrs = (
                f'tvg-id="{safe_attr(cid)}" '
                f'tvg-name="{safe_attr(name)}" '
                f'tvg-logo="{safe_attr(logo)}" '
                f'group-title="{safe_attr(str(group))}"'
            )
            lines.append(f"#EXTINF:-1 {attrs},{safe_attr(name)}")
            lines.append(stream)
            success += 1
            print(f"[OK] {name}")
        except requests.RequestException as exc:
            denied += 1
            print(f"[ERROR] {name} ({cid}): {exc}")

    # Bo'sh yoki barcha kanallar xato bo'lganida eski playlistni yo'qotmaslik.
    if success == 0:
        raise RuntimeError(
            f"Hech qanday ishlaydigan stream topilmadi (tekshirilgan: {len(unique)}). "
            "Eski playlist saqlab qolindi."
        )

    OUTPUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nTayyor: {success} ta kanal, o'tkazib yuborildi: {denied} ta.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"FATAL: {exc}", file=sys.stderr)
        sys.exit(1)
