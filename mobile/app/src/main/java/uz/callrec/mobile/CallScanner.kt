package uz.callrec.mobile

import android.content.Context
import android.provider.CallLog
import android.util.Log
import java.time.Instant
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.temporal.ChronoUnit
import java.util.UUID

/**
 * Qo'ng'iroqlar jurnalini o'qib, har bir gaplashilgan qo'ng'iroq uchun yozuv faylini
 * topadi va navbatga qo'yadi. Faqat rozilik berilgandan KEYINGI qo'ng'iroqlar.
 */
object CallScanner {
    private const val TAG = "CallRec"
    private const val WAIT_FOR_FILE_MS = 10 * 60 * 1000L  // fayl 10 daqiqada paydo bo'lmasa — yo'q
    private const val DONE_PREFS = "callrec_done"

    data class Result(val queued: Int, val missing: Int, val waiting: Int)

    fun scan(ctx: Context): Result {
        val p = Prefs(ctx)
        if (!p.registered || p.consentAt == 0L) return Result(0, 0, 0)
        val done = ctx.getSharedPreferences(DONE_PREFS, Context.MODE_PRIVATE)
        val from = maxOf(p.scannedUntil, p.consentAt)
        val now = System.currentTimeMillis()
        var nextFrom = now
        var queued = 0
        var missing = 0
        var waiting = 0

        val proj = arrayOf(
            CallLog.Calls._ID, CallLog.Calls.NUMBER, CallLog.Calls.TYPE,
            CallLog.Calls.DATE, CallLog.Calls.DURATION,
        )
        ctx.contentResolver.query(
            CallLog.Calls.CONTENT_URI, proj, "${CallLog.Calls.DATE} >= ?",
            arrayOf("$from"), "${CallLog.Calls.DATE} ASC",
        )?.use { c ->
            while (c.moveToNext()) {
                val type = c.getInt(2)
                val direction = when (type) {
                    CallLog.Calls.INCOMING_TYPE -> "in"
                    CallLog.Calls.OUTGOING_TYPE -> "out"
                    else -> continue  // o'tkazib yuborilgan, rad etilgan va h.k.
                }
                val duration = c.getInt(4)
                if (duration <= 0) continue  // gaplashilmagan
                val logId = c.getLong(0)
                val number = c.getString(1).orEmpty().ifEmpty { "unknown" }
                val start = c.getLong(3)
                val end = start + duration * 1000L
                val callId = UUID.nameUUIDFromBytes("${p.token.take(12)}|$logId|$start".toByteArray()).toString()
                if (done.contains(callId) || UploadQueue.contains(ctx, callId)) continue

                val found = RecordingFinder.find(ctx, start, end, duration, number)
                    ?.takeIf { !done.contains(it.key) }  // bitta faylni ikki qo'ng'iroqqa bermaymiz
                when {
                    found != null -> {
                        val started = OffsetDateTime.ofInstant(
                            Instant.ofEpochMilli(start).truncatedTo(ChronoUnit.SECONDS),
                            ZoneId.systemDefault(),
                        ).toString()
                        UploadQueue.add(
                            ctx,
                            QueueItem(callId, number, direction, started, duration, found.displayName),
                            found.uri,
                        )
                        done.edit().putBoolean(callId, true).putBoolean(found.key, true).apply()
                        queued++
                    }
                    now - end < WAIT_FOR_FILE_MS -> {
                        // Telefon faylni hali saqlab ulgurmagan — keyingi skanerlashda qayta qaraymiz.
                        nextFrom = minOf(nextFrom, start)
                        waiting++
                    }
                    else -> {
                        Log.w(TAG, "Yozuv topilmadi: $number ${duration}s")
                        done.edit().putBoolean(callId, true).apply()
                        missing++
                    }
                }
            }
        }
        p.scannedUntil = nextFrom
        if (missing > 0) p.missingCount = p.missingCount + missing
        return Result(queued, missing, waiting)
    }
}
