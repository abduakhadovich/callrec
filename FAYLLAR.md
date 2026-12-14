# CallRec — har bir fayl izohi

Asosiy yo‘riqnoma — `README.md`.

## `server\` — Ubuntu server uchun

| Fayl | Izoh | Qachon ishlatiladi |
|---|---|---|
| `step1.sh` | Tizim sozlamasi: hostname, vaqt zonasi, 80 GB diskni /data ga ulash, paketlar (python, PostgreSQL, nginx, ffmpeg), `callrec` foydalanuvchisi, ufw (22, 443) | Yangi serverda bir marta |
| `step2.sh` | PostgreSQL rol va baza `callrec`, `schema.sql` ni qo‘llash, sinov yozuvi | Yangi serverda bir marta |
| `schema.sql` | Jadvallar: `operators`, `calls`, `audit_log` va indekslar | step2.sh ichidan |
| `step3.sh` | Dasturni o‘rnatish/yangilash: kodni /opt/callrec ga, venv, `.env` (birinchi marta ADMIN_KEY yaratadi), systemd xizmati, sertifikat, nginx | Har safar kod o‘zgarganda |
| `callrec\app\main.py` | FastAPI: API manzillari (ro‘yxat, WebSocket, start/stop, yuklash, qidiruv, tinglash) | Serverda ishlaydi |
| `callrec\app\db.py` | Baza bilan ishlash funksiyalari (ulanishlar havzasi) | — |
| `callrec\app\ws.py` | Onlayn operatorlar ro‘yxati (WebSocket) | — |
| `callrec\app\ami.py` | 4-bosqich: Asterisk AMI mijozi. Login va qayta ulanish bajaradi, BridgeEnter/BridgeLeave/Hangup hodisalaridan start_call/stop_call chaqiradi. Yo‘nalish va mijoz raqamini aniqlaydi. ATS uzilganda ochiq qo‘ng‘iroqlarni yopadi. `.env` da `AMI_HOST` bo‘lmasa o‘chiq turadi | Serverda ishlaydi (holat: `/api/health`, `/api/ami`) |
| `fake_ami.py` | Sinov uchun soxta Asterisk AMI (stdlib). Asterisk 12+ formatida kiruvchi, chiquvchi, ichki, javobsiz va uzilish ssenariylarini yuboradi | `client\test4.py` ishlatadi |
| `callrec\requirements.txt` | Server Python kutubxonalari (aniq versiyalar) | step3.sh |
| `callrec\deploy\callrec.service` | systemd xizmati (127.0.0.1:8000, cheklangan huquqlar) | step3.sh |
| `callrec\deploy\nginx-callrec.conf` | nginx: HTTPS 443, /ws, 200 MB yuklash | step3.sh |
| `test3.py` | API ni to‘liq sinash (19 tekshiruv), oxirida o‘zi tozalaydi | Yangilashdan keyin |
| `set-password.ps1` | `ADMIN_USER` parolini yashirin kiritib almashtirish (parol hech qayerga yozilmaydi) | Parol almashtirishda |
| `adm.sh` | Serverdagi admin yordamchisi: ro‘yxatdan o‘tkazish, qo‘ng‘iroq start/stop, holat, oxirgi qo‘ng‘iroqlar (`last`), AMI holati (`ami`), soxta AMI’ni vaqtincha ulash (`ami-test-on/off`), sinov operatorini o‘chirish (`purge`). ADMIN_KEY ni serverning o‘zida o‘qiydi | Sinov va qo‘lda boshqaruv (test6.py ishlatadi) |
| `step8-backup.sh` | Kunlik zaxirani o‘rnatadi: `/opt/callrec/backup.sh`, systemd timer, `/data/backups/db`, ADMIN_USER ni `callrec` guruhiga (o‘qish uchun) qo‘shadi | Bir marta (**o‘rnatilgan, 2026-12-09**) |
| `backup\callrec-backup.sh` | `pg_dump` → `/data/backups/db/callrec_<sana>.dump`, o‘qilishini tekshiradi, 14 kundan eskisini o‘chiradi | Timer har kuni 12:30 |
| `backup\callrec-backup.service`, `.timer` | systemd birliklari (callrec nomidan; server o‘chiq bo‘lsa yonganda bajariladi) | step8-backup.sh |
| `set-lan-ip.sh` | LAN IP ni almashtiradi: ARP bilan bo‘shligini tekshiradi, netplan, sertifikat (SAN), `callrec-ipcheck` to‘qnashuv nazorati (har 5 daqiqa). Ishlatish: `sudo bash set-lan-ip.sh SERVER_IP` | IP o‘zgarganda (**2026-12-09: .10 → .250**) |
| `hostonly.sh` | Ikkinchi tarmoq kartasiga HOSTONLY_IP beradi (netplan `60-hostonly.yaml`) — IP to‘qnashuvidan mustaqil boshqaruv kanali | Bir marta (**o‘rnatilgan, 2026-12-09**) |

## `client\` — operator kompyuteri uchun (Windows)

| Fayl | Izoh |
|---|---|
| `callrec_client.py` | Client dasturi v0.6.2 (sukut server `https://SERVER_IP`): tray belgisi, ro‘yxat oynasi, WebSocket, 2 kanalli yozuv, MP3, yuklash navbati; qayta ulanganda yo‘qolgan start/stop ni tiklash, 4 soatlik maksimal yozuv himoyasi (`CALLREC_MAX_CALL_SEC`). Bitta nusxa ro‘yxat oynasidan oldin tekshiriladi. Flaglar: `--register`, `--selftest N`, `--console` |
| `installer\install.ps1` | O‘rnatuvchi (admin): `C:\Program Files\CallRec` ga nusxalaydi, `C:\ProgramData\CallRec` ga Users uchun Modify huquqi beradi. “CallRec Client” vazifasini yaratadi: har qanday foydalanuvchi kirganda ishga tushadi, keyin har 5 daqiqada tekshiradi (yopilsa qayta yoqadi, ikkinchi nusxa ochilmaydi). Qayta ishga tushirish = yangilash |
| `installer\uninstall.ps1` | O‘chirish: vazifa va dastur o‘chiriladi. ProgramData saqlanadi (yuklanmagan yozuvlar haqida ogohlantiradi). `-Purge` — uni ham o‘chiradi |
| `installer\Install.cmd`, `Uninstall.cmd` | Ikki marta bosiladigan ishga tushirgichlar: admin huquqini so‘raydi |
| `test4.py` | 4-bosqich sinovi: serverda soxta AMI ni ishga tushiradi va `.env` ga vaqtincha ulaydi. Haqiqiy client bilan 6 ssenariyni tekshiradi (22 tekshiruv): kiruvchi, chiquvchi, ichki, javobsiz/ro‘yxatda yo‘q raqam, ATS uzilishi, noto‘g‘ri parol. Oxirida `.env` ni qaytaradi |
| `test6.py` | 6-bosqich chidamlilik sinovi: 8 ssenariy (oddiy, qisqa, server qayta ishga tushishi, kech start, server yo‘qligida navbat, client o‘ldirilishi, 60 daqiqalik yuklash, stop’siz yozuv). Vaqtinchalik “Sinov 6” (ext 9906) operatorini yaratib, oxirida o‘chiradi. `$env:CALLREC_TEST_EXE=<CallRec.exe yo‘li>` berilsa python skript o‘rniga yig‘ilgan exe sinaladi (test4 ham) |
| `requirements.txt` | Client kutubxonalari (soundcard, numpy, websockets, pystray, pyinstaller …) |
| `install-python.ps1` | Python 3.11 o‘rnatuvchisini (`downloads\` ga qo‘yiladi) ni jim rejimda o‘rnatadi |
| `run-dev.ps1` | Sinov rejimi: admin kalitini clipboard’ga olib, client’ni konsol bilan ishga tushiradi |
| `copy-admin-key.ps1` | Serverdan ADMIN_KEY ni ekranga chiqarmasdan clipboard’ga oladi |

## `tools\` — yordamchi skriptlar

| Fayl | Izoh |
|---|---|
| `start-server.ps1` | VM’ni fon rejimida yoqadi (yoniq bo‘lsa tegmaydi), HOSTONLY_IP javobini kutadi, LAN SERVER_IP:443 holatini va ARP bo‘yicha IP to‘qnashuvini logga yozadi. Log: `%LOCALAPPDATA%\CallRec-vm.log` |
| `stop-server.ps1` | VM’ni to‘g‘ri (ACPI) o‘chiradi — kompyuterni o‘chirishdan oldin |
| `vm-autostart-install.ps1` | Windows’ga kirilganda VM’ni avtomatik yoqish vazifasini yaratadi (**o‘rnatilgan, 2026-12-09**) |
| `vm-autostart-remove.ps1` | Avtoyoqilish vazifasini o‘chiradi |
| `set-ami.ps1` | Serverni haqiqiy ATS ga ulaydi: ATS IP, port va foydalanuvchini so‘raydi, AMI parolini yashirin oladi va faqat serverdagi `.env` ga yozadi (.env zaxiralanadi). Keyin ulanishni tekshiradi. `-Disable` — o‘chirish. Ichida ATS tomoni uchun `manager.conf` namunasi bor |
| `build-client.ps1` | 9-bosqich: PyInstaller (onedir, konsolsiz, ikonka va versiya ma’lumoti bilan) yordamida `CallRec.exe` ni yig‘adi, ffmpeg.exe va `client\installer\` skriptlarini qo‘shib `dist\CallRec-Setup-<versiya>\` papka va `.zip` yaratadi. Oraliq fayllar: `DEV_PAPKA\build` |
| `backup-pull.ps1` | Serverdagi yozuvlar va baza dump’larini `ZAXIRA_PAPKA` ga (yoki `-Dest`) olib keladi: faqat yangi fayllar, tar(pax) oqimi, hajm tekshiruvi, log `backup.log` |
| `backup-task-install.ps1` | “CallRec backup pull” vazifasi — har kuni 13:00 (**o‘rnatilgan, 2026-12-09**) |
| `check.sh` | Server holatini bitta buyruqda tekshiradi (tarmoq va IP to‘qnashuvi, xizmatlar, disk, baza, firewall, sertifikat, xatolar, zaxira) |
| `vmkeys.ps1`, `vmtype.ps1` | VM konsoliga tugma/matn yuborish — faqat SSH ishlamay qolganda favqulodda |

## `mobile\` — Android ilova (eksperimental)

| Fayl | Izoh |
|---|---|
| `app/src/main/java/uz/callrec/mobile/*.kt` | Ro‘yxatdan o‘tish, qo‘ng‘iroqlar jurnalini skanerlash, telefon yozuvini topish, yuklash navbati (WorkManager) |
| `build_apk.ps1` | Debug APK yig‘ish (JDK 17, Android SDK 35, Gradle 8.9) |
| `README.md` | Ishlash tartibi, cheklovlar va o‘rnatish |

## Ataylab saqlanmagan narsalar

- Parollar, ADMIN_KEY, SSH yopiq kalit — hech bir faylda yo‘q.
- Client token’i — faqat operator kompyuterida DPAPI bilan shifrlangan holda.
