package uz.callrec.mobile

import android.content.ContentUris
import android.content.Context
import android.net.Uri
import android.os.Build
import android.provider.MediaStore
import kotlin.math.abs

/**
 * Telefonning o'z qo'ng'iroq yozuvchisi (Samsung, Xiaomi, Honor, Oppo, Vivo va h.k.)
 * saqlagan faylni MediaStore orqali topadi.
 *
 * Android 10+ da oddiy ilova qo'ng'iroq ovozini o'zi yoza olmaydi, shuning uchun
 * telefonning o'rnatilgan "avtomatik yozish" funksiyasi yoqilgan bo'lishi kerak.
 */
object RecordingFinder {
    data class Found(val uri: Uri, val displayName: String, val key: String)

    // Papka yoki fayl nomida shu so'zlardan biri bo'lsa — qo'ng'iroq yozuvi deb hisoblaymiz.
    private val HINTS = listOf("call", "record", "rec", "запис", "yozuv")

    fun find(ctx: Context, startMs: Long, endMs: Long, durationSec: Int, number: String): Found? {
        val uri = MediaStore.Audio.Media.EXTERNAL_CONTENT_URI
        val pathCol =
            if (Build.VERSION.SDK_INT >= 29) MediaStore.Audio.Media.RELATIVE_PATH
            else MediaStore.Audio.Media.DATA
        val proj = arrayOf(
            MediaStore.Audio.Media._ID,
            MediaStore.Audio.Media.DISPLAY_NAME,
            MediaStore.Audio.Media.DATE_ADDED,
            MediaStore.Audio.Media.DATE_MODIFIED,
            MediaStore.Audio.Media.DURATION,
            pathCol,
        )
        // Fayl qo'ng'iroq boshlanishidan 1 daqiqa oldin .. tugaganidan 10 daqiqa keyin paydo bo'ladi.
        val from = startMs / 1000 - 60
        val to = endMs / 1000 + 600
        val sel = "${MediaStore.Audio.Media.DATE_MODIFIED} BETWEEN ? AND ?"
        val digits = number.filter { it.isDigit() }.takeLast(7)

        var best: Found? = null
        var bestScore = Long.MIN_VALUE
        ctx.contentResolver.query(uri, proj, sel, arrayOf("$from", "$to"), null)?.use { c ->
            val iId = c.getColumnIndexOrThrow(MediaStore.Audio.Media._ID)
            val iName = c.getColumnIndexOrThrow(MediaStore.Audio.Media.DISPLAY_NAME)
            val iMod = c.getColumnIndexOrThrow(MediaStore.Audio.Media.DATE_MODIFIED)
            val iDur = c.getColumnIndexOrThrow(MediaStore.Audio.Media.DURATION)
            val iPath = c.getColumnIndexOrThrow(pathCol)
            while (c.moveToNext()) {
                val name = c.getString(iName).orEmpty()
                val path = (c.getString(iPath).orEmpty() + "/" + name).lowercase()
                if (HINTS.none { path.contains(it) }) continue

                var score = 0L
                if (digits.length >= 7 && name.filter { it.isDigit() }.contains(digits)) score += 1000
                // Fayl o'zgargan vaqt qo'ng'iroq tugashiga qanchalik yaqin
                score -= abs(c.getLong(iMod) - endMs / 1000)
                // Audio davomiyligi qo'ng'iroq davomiyligiga qanchalik yaqin (ms -> s)
                val durMs = c.getLong(iDur)
                if (durMs > 0) score -= abs(durMs / 1000 - durationSec) * 2
                if (score > bestScore) {
                    bestScore = score
                    val id = c.getLong(iId)
                    best = Found(ContentUris.withAppendedId(uri, id), name, "media:$id")
                }
            }
        }
        return best
    }
}
