# ITV → GitHub auto playlist

GitHub Actions har 10 daqiqada ITV katalogini olib, kanallarning HLS manzillarini tekshiradi va `playlist.m3u` faylini yangilaydi.

> Muhim: ITV API avtorizatsiyasi va barcha kanallar ro'yxatini qaytaradigan katalog endpointi kerak. Ushbu loyiha API himoyasini chetlab o'tmaydi. Faqat sizda qonuniy kirish huquqi bo'lgan ITV hisobidan foydalaning.

## 1. GitHub'ga yuklash
1. GitHub'da yangi repository oching (masalan `itv-playlist`).
2. ZIP ichidagi fayllarni repository root'iga yuklang.
3. `Settings → Secrets and variables → Actions → New repository secret` orqali quyidagi secretlarni kiriting.

## 2. Kerakli GitHub Secrets

| Secret | Qiymati |
|---|---|
| `ITV_BEARER` | `Bearer ` prefiksisiz token |
| `ITV_DEV_UID` | `X-Itv-Dev-Uid` qiymati |
| `ITV_SECURE_TOKEN` | `X-Itv-Secure-Token` qiymati |
| `ITV_ID` | `X-Itv-Id` qiymati |
| `ITV_CHANNELS_URL` | ITV'dan barcha kanallar ro'yxatini qaytaradigan katalog API URL |

`ITV_CHANNELS_URL` endpointi JSON ro'yxat yoki `data` ichidagi ro'yxat qaytarishi kerak. Har bir kanal obyektida `id` yoki `channelId`, hamda `name` bo'lishi tavsiya etiladi.

## 3. API endpoint
Stream olish uchun loyiha quyidagi endpointdan foydalanadi:

`https://gw.itv.uz/api/v1/iptv/channels/show?channelId=KANAL_ID&videoFormat=hls`

Agar ITV API sizning hisobingiz uchun boshqa endpoint yoki parametr talab qilsa, `itv.py` ichidagi `SHOW_URL` va parametrlarni moslang.

## 4. Ishga tushirish
- `Actions` bo'limiga o'ting.
- `ITV playlist update` workflow'ini tanlang.
- `Run workflow` bosing.
- Natijani `playlist.m3u` faylidan ko'ring.

RAW playlist:
`https://raw.githubusercontent.com/USERNAME/REPOSITORY/main/playlist.m3u`

## 5. Xavfsizlik va diagnostika
- Tokenlarni kodga yoki `playlist.m3u` ichiga yozmang.
- GitHub Secrets'dan foydalaning.
- `Unauthorized action` yoki `subscription_status=buy` qaytsa, bu kanal/hisob uchun ITV ruxsati yo'qligini anglatishi mumkin. Skript bunday javobni playlistga qo'shmaydi.
- Katalog endpointi noma'lum bo'lsa, `ITV_CHANNELS_URL` ni taxminiy URL bilan to'ldirmang: ITV'dan ishlaydigan rasmiy endpointni aniqlang.
