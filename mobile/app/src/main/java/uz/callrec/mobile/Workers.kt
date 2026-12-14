package uz.callrec.mobile

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.telephony.TelephonyManager
import android.util.Log
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.Worker
import androidx.work.WorkerParameters
import java.util.concurrent.TimeUnit

/** Jurnalni skanerlaydi, heartbeat yuboradi va yuklashni ishga tushiradi. */
class ScanWorker(ctx: Context, params: WorkerParameters) : Worker(ctx, params) {
    override fun doWork(): Result {
        val r = runCatching { CallScanner.scan(applicationContext) }
            .onFailure { Log.e("CallRec", "Skanerlash xatosi", it) }
            .getOrNull()
        val p = Prefs(applicationContext)
        runCatching { Api.heartbeat(p.server, p.token) }
        if (UploadQueue.size(applicationContext) > 0) Scheduler.uploadNow(applicationContext)
        // Fayli hali paydo bo'lmagan qo'ng'iroq bor — 2 daqiqadan keyin yana qaraymiz.
        if (r != null && r.waiting > 0) Scheduler.scanNow(applicationContext, delaySec = 120)
        return Result.success()
    }
}

/** Navbatdagi yozuvlarni yuklaydi; xato bo'lsa WorkManager keyinroq qayta urinadi. */
class UploadWorker(ctx: Context, params: WorkerParameters) : Worker(ctx, params) {
    override fun doWork(): Result {
        val ctx = applicationContext
        val p = Prefs(ctx)
        var failed = false
        for ((item, audio) in UploadQueue.items(ctx)) {
            try {
                val r = Api.uploadCall(p.server, p.token, item, audio)
                val ok = r.optString("sha256") == UploadQueue.sha256(audio) &&
                    r.optLong("size") == audio.length()
                if (!ok) throw IllegalStateException("Server tasdig'i mos emas")
                UploadQueue.remove(ctx, item.callId)
                p.lastUploadAt = System.currentTimeMillis()
                p.lastError = ""
            } catch (e: Exception) {
                Log.w("CallRec", "Yuklash xatosi ${item.callId}", e)
                p.lastError = e.message ?: e.toString()
                failed = true
                if (e is Api.ApiError && e.code == 401) return Result.failure() // token bekor
            }
        }
        return if (failed) Result.retry() else Result.success()
    }
}

object Scheduler {
    private val online = Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()

    /** Ilova ochilganda, ro'yxatdan o'tganda va telefon yoqilganda chaqiriladi. */
    fun ensure(ctx: Context) {
        val wm = WorkManager.getInstance(ctx)
        wm.enqueueUniquePeriodicWork(
            "scan-periodic", ExistingPeriodicWorkPolicy.KEEP,
            PeriodicWorkRequestBuilder<ScanWorker>(15, TimeUnit.MINUTES).build(),
        )
        scanNow(ctx)
    }

    fun scanNow(ctx: Context, delaySec: Long = 0) {
        WorkManager.getInstance(ctx).enqueueUniqueWork(
            "scan-now-$delaySec", ExistingWorkPolicy.REPLACE,
            OneTimeWorkRequestBuilder<ScanWorker>().setInitialDelay(delaySec, TimeUnit.SECONDS).build(),
        )
    }

    fun uploadNow(ctx: Context) {
        WorkManager.getInstance(ctx).enqueueUniqueWork(
            "upload", ExistingWorkPolicy.APPEND_OR_REPLACE,
            OneTimeWorkRequestBuilder<UploadWorker>()
                .setConstraints(online)
                // 1 daqiqadan boshlab ikki barobar oshib boradi (WorkManager chegarasi 5 soat)
                .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 1, TimeUnit.MINUTES)
                .build(),
        )
    }
}

/** Qo'ng'iroq tugadi (IDLE) — telefon faylni saqlab ulgurishi uchun 20 s kutib skanerlaymiz. */
class CallStateReceiver : BroadcastReceiver() {
    override fun onReceive(ctx: Context, intent: Intent) {
        if (intent.getStringExtra(TelephonyManager.EXTRA_STATE) == TelephonyManager.EXTRA_STATE_IDLE &&
            Prefs(ctx).registered
        ) Scheduler.scanNow(ctx, delaySec = 20)
    }
}

class BootReceiver : BroadcastReceiver() {
    override fun onReceive(ctx: Context, intent: Intent) {
        if (intent.action == Intent.ACTION_BOOT_COMPLETED && Prefs(ctx).registered) Scheduler.ensure(ctx)
    }
}
