# CallRec — operator qo'ng'iroqlarini avtomatik yozish tizimi

Call-markaz operatorlarining suhbatlarini avtomatik yozib, markaziy serverga yig'adigan tizim.
Har bir yozuv operator, sana, yo'nalish va mijoz raqami bo'yicha saqlanadi, keyin qidirish va
tinglash mumkin. Qo'ng'iroqning boshlanishi va tugashi IP-ATS'dan (Asterisk AMI) avtomatik olinadi.

## Imkoniyatlar

- **Server** (Ubuntu, FastAPI, PostgreSQL, nginx HTTPS): operatorlarni ro'yxatga olish, WebSocket orqali
  client'larga start/stop buyruqlari, yozuvlarni qabul qilish (SHA-256 tekshiruvi), qidiruv va tinglash, audit jurnali
- **Asterisk AMI integratsiyasi**: `BridgeEnter` da yozuv boshlanadi, `BridgeLeave`/`Hangup` da to'xtaydi.
  Yo'nalish (kiruvchi/chiquvchi) va mijoz raqami aniqlanadi; ATS uzilsa, ochiq qo'ng'iroqlar yopiladi
- **Windows client** (operator kompyuteri): tray ilova, 2 kanalli yozuv (mikrofon + karnay), MP3,
  internet yo'qolsa navbat va qayta yuborish, qayta ulanganda yo'qolgan start/stop'ni tiklash,
  4 soatlik maksimal yozuv himoyasi, bitta nusxa qoidasi
- **O'rnatuvchi**: PyInstaller bilan yig'ilgan `CallRec.exe`, `Install.cmd` / `Uninstall.cmd`,
  har bir foydalanuvchi kirganda avtomatik ishga tushish
- **Zaxira**: serverda har kuni `pg_dump` (14 kun saqlanadi), Windows'ga kunlik yozuvlar va dump'larni olib kelish
- **Android ilova** (`mobile/`, eksperimental): telefonning o'z yozuvchisi saqlagan faylni topib, serverga yuboradi

## Arxitektura

```
 Asterisk ATS ──AMI──▶ ┌──────────────────────────────┐
                       │ Server (Ubuntu)              │
 Operator PC  ◀──WS──▶ │  nginx HTTPS → FastAPI       │──▶ PostgreSQL (operators, calls, audit_log)
 (CallRec.exe) ─MP3──▶ │  uvicorn (1 worker)          │──▶ /data/recordings/<operator>/<sana>/
                       └──────────────────────────────┘
```

| Papka | Vazifasi |
|---|---|
| `server/` | FastAPI ilova (`callrec/app`), o'rnatish skriptlari `step1–3.sh`, zaxira `step8-backup.sh`, soxta AMI (`fake_ami.py`) |
| `client/` | Operator dasturi `callrec_client.py`, o'rnatuvchi `installer/`, sinovlar `test4.py`, `test6.py` |
| `tools/` | Client'ni yig'ish, zaxirani olib kelish, ATS'ga ulash (`set-ami.ps1`), VirtualBox VM boshqaruvi |
| `mobile/` | Android ilova (Kotlin) |

Har bir fayl izohi: [`FAYLLAR.md`](FAYLLAR.md).

## Ishga tushirish (qisqacha)

1. **Server** (Ubuntu 24.04): `server/step1.sh` (tizim, PostgreSQL, nginx, ufw) → `server/step2.sh` (baza) →
   `server/step3.sh` (ilova, `.env` va `ADMIN_KEY` yaratiladi, systemd, sertifikat). Kod yangilanganda faqat `step3.sh`.
2. **ATS**: Asterisk'da AMI foydalanuvchisi yarating (`read = call`), so'ng `tools/set-ami.ps1`. Holat: `https://SERVER_IP/api/health`.
3. **Client**: `tools/build-client.ps1` → `dist/CallRec-Setup-<versiya>.zip`. Operator kompyuterida `Install.cmd` (admin).
   Birinchi ishga tushishda server manzili va admin kaliti bilan ro'yxatdan o'tiladi.
4. **Zaxira**: `server/step8-backup.sh` (server) va `tools/backup-task-install.ps1` (Windows).

Shell skriptlar Windows'da tahrir qilinsa, serverga ko'chirgach `sed -i 's/\r$//' <fayl>` bajaring.

## Sinovlar

| Sinov | Nima tekshiradi | Natija |
|---|---|---|
| `server/test3.py` | API: ro'yxat, start/stop, yuklash, qidiruv, tinglash | 19/19 |
| `client/test4.py` | Soxta AMI bilan 6 ssenariy: kiruvchi, chiquvchi, ichki, javobsiz, ATS uzilishi, noto'g'ri parol | 22/22 |
| `client/test6.py` | Chidamlilik: server qayta ishga tushishi, internet yo'qligida navbat, client o'ldirilishi, 60 daqiqalik yuklash va h.k. | 21/21 |

`test4` va `test6` haqiqiy server bilan ishlaydi; yig'ilgan exe'ni sinash uchun `CALLREC_TEST_EXE` ni bering.

## Xavfsizlik

- Parollar, `ADMIN_KEY` va SSH yopiq kalit repoda yo'q: `ADMIN_KEY` faqat serverdagi `/opt/callrec/.env` da
- Operator token'i serverda faqat SHA-256 hash ko'rinishida saqlanadi; client'da Windows DPAPI bilan shifrlangan
- Admin kaliti `secrets.compare_digest` bilan tekshiriladi
- uvicorn faqat `127.0.0.1` da, tashqariga nginx HTTPS orqali; systemd xizmati cheklangan huquqlar bilan
- Server firewall'i (ufw) faqat 22 va 443 portlarni ochadi

## Holat

| Bosqich | Holat |
|---|---|
| Server, baza, API | Tayyor, sinovdan o'tgan |
| Asterisk AMI | Kod tayyor, soxta AMI bilan sinalgan; haqiqiy ATS'da sinov kutilmoqda |
| Windows client v0.6.2 va o'rnatuvchi | Tayyor; `Install.cmd` ning admin rejimidagi o'rnatishi hali sinalmagan |
| Zaxira | Tayyor |
| Android ilova | **Eksperimental.** Dastlabki server API'si (`/api/mobile/calls`) uchun yozilgan; joriy server (0.4.0) da bu endpoint hali yo'q |

Versiyalar: server 0.4.0, client 0.6.2.

## Muallif

**Jasurbek Norpulatov** — [GitHub](https://github.com/abduakhadovich) · [Telegram](https://t.me/abduahadovich)
