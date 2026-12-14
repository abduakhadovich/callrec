# CallRec Mobile (Android)

Operator telefoniga o'rnatiladi. Ro'yxatdan o'tish va rozilikdan keyin har bir gaplashilgan
qo'ng'iroq yozuvini serverdagi operator papkasiga yuboradi:
`<Operator>/<sana>/<sana_vaqt>_<mijoz raqami>.<m4a|mp3|amr>`.

## Qanday ishlaydi

1. Qo'ng'iroq tugaydi → `CallStateReceiver` 20 soniyadan keyin skanerlashni boshlaydi
   (shuningdek har 15 daqiqada `ScanWorker`).
2. `CallScanner` qo'ng'iroqlar jurnalidan raqam, yo'nalish, vaqt, davomiylikni oladi.
3. `RecordingFinder` telefonning o'z yozuvchisi saqlagan faylni vaqt, davomiylik va raqam bo'yicha topadi.
4. Fayl nusxasi ilova ichidagi navbatga ko'chiriladi; `UploadWorker` uni `/api/mobile/calls` ga yuboradi
   va server SHA-256 ni tasdiqlagach o'chiradi. Internet bo'lmasa — keyinroq qayta urinadi.
5. Rozilikdan oldingi qo'ng'iroqlar hech qachon yuborilmaydi.

## Cheklovlar (muhim)

- Android 10+ da oddiy ilova qo'ng'iroq ovozini o'zi yoza olmaydi. Shuning uchun **telefonning o'z
  avtomatik yozish funksiyasi** yoqilgan bo'lishi kerak (Samsung, Xiaomi, Honor, Oppo/Realme, Vivo
  va boshqalarda bor; ayrim mamlakat/proshivkalarda yo'q).
- **iPhone'da ishlamaydi**: iOS ilovalarga qo'ng'iroq yozuviga kirish bermaydi.
- Ilova Google Play orqali emas, APK fayl sifatida tarqatiladi (qo'ng'iroqlar jurnaliga ruxsat
  Play siyosatida cheklangan).
- Server telefonlardan ochiq bo'lishi kerak: internetdan HTTPS (haqiqiy sertifikat) yoki VPN.

## Yig'ish

Kerakli vositalar: JDK 17, Android SDK (platforma 35), Gradle 8.9.

```powershell
.\build_apk.ps1
```

Natija: `..\dist\CallRec-mobile-<versiya>-debug.apk`. Hozircha debug imzosi bilan — sinov uchun
yetarli; operatorlarga tarqatishdan oldin o'z kalitingiz (keystore) bilan release imzolash kerak.

## Telefonga o'rnatish

APK ni telefonga o'tkazing (USB, Telegram va h.k.) → oching → «Noma'lum manbalardan o'rnatish»ga
ruxsat bering → o'rnating.
