package uz.callrec.mobile

import android.content.Context
import android.net.Uri
import org.json.JSONObject
import java.io.File
import java.security.MessageDigest

data class QueueItem(
    val callId: String,
    val number: String,
    val direction: String,   // in / out
    val startedIso: String,  // 2026-12-10T14:30:22+05:00
    val durationSec: Int,
    val fileName: String,    // asl fayl nomi (kengaytmasi server uchun kerak)
) {
    fun toJson(): String = JSONObject()
        .put("callId", callId).put("number", number).put("direction", direction)
        .put("startedIso", startedIso).put("durationSec", durationSec)
        .put("fileName", fileName).toString()

    companion object {
        fun fromJson(s: String) = JSONObject(s).run {
            QueueItem(
                getString("callId"), getString("number"), getString("direction"),
                getString("startedIso"), getInt("durationSec"), getString("fileName"),
            )
        }
    }
}

/**
 * Yuklash navbati ilovaning ichki xotirasida: <callId>.json + <callId>.audio.
 * Yozuv nusxasi shu yerda saqlanadi — operator asl faylni o'chirsa ham yo'qolmaydi.
 * Nusxa faqat server SHA-256 va hajmni tasdiqlagandan keyin o'chiriladi.
 */
object UploadQueue {
    private fun dir(ctx: Context) = File(ctx.filesDir, "queue").apply { mkdirs() }

    fun contains(ctx: Context, callId: String) = File(dir(ctx), "$callId.json").exists()

    fun add(ctx: Context, item: QueueItem, source: Uri) {
        val audio = File(dir(ctx), "${item.callId}.audio")
        val tmp = File(dir(ctx), "${item.callId}.audio.part")
        ctx.contentResolver.openInputStream(source)!!.use { input ->
            tmp.outputStream().use { input.copyTo(it) }
        }
        tmp.renameTo(audio)
        // json oxirida yoziladi: json bor bo'lsa audio albatta to'liq.
        File(dir(ctx), "${item.callId}.json").writeText(item.toJson())
    }

    fun items(ctx: Context): List<Pair<QueueItem, File>> =
        dir(ctx).listFiles { f -> f.name.endsWith(".json") }.orEmpty().sortedBy { it.name }
            .mapNotNull { j ->
                val audio = File(dir(ctx), j.name.removeSuffix(".json") + ".audio")
                if (audio.exists()) QueueItem.fromJson(j.readText()) to audio else null
            }

    fun remove(ctx: Context, callId: String) {
        File(dir(ctx), "$callId.audio").delete()
        File(dir(ctx), "$callId.json").delete()
    }

    fun size(ctx: Context) = items(ctx).size

    fun sha256(f: File): String {
        val md = MessageDigest.getInstance("SHA-256")
        f.inputStream().use { s ->
            val buf = ByteArray(1 shl 16)
            while (true) {
                val n = s.read(buf)
                if (n < 0) break
                md.update(buf, 0, n)
            }
        }
        return md.digest().joinToString("") { "%02x".format(it) }
    }
}
