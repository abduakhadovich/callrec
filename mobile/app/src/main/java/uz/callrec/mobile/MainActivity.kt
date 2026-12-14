package uz.callrec.mobile

import android.Manifest
import android.annotation.SuppressLint
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.PowerManager
import android.provider.Settings
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** Holat oynasi. Operator uchun "chiqish" yoki "o'chirish" tugmasi yo'q. */
class MainActivity : AppCompatActivity() {
    private lateinit var status: TextView

    private val perms: Array<String>
        get() = buildList {
            add(Manifest.permission.READ_PHONE_STATE)
            add(Manifest.permission.READ_CALL_LOG)
            if (Build.VERSION.SDK_INT >= 33) {
                add(Manifest.permission.READ_MEDIA_AUDIO)
                add(Manifest.permission.POST_NOTIFICATIONS)
            } else {
                add(Manifest.permission.READ_EXTERNAL_STORAGE)
            }
        }.toTypedArray()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val pad = (16 * resources.displayMetrics.density).toInt()
        val col = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(pad, pad, pad, pad)
        }
        status = TextView(this).apply { textSize = 16f }
        col.addView(status)
        col.addView(Button(this).apply {
            text = "Ruxsatlarni berish"
            setOnClickListener { ActivityCompat.requestPermissions(this@MainActivity, perms, 1) }
        })
        col.addView(Button(this).apply {
            text = "Batareya cheklovini o'chirish"
            setOnClickListener { askBatteryExemption() }
        })
        col.addView(Button(this).apply {
            text = "Hozir tekshirish"
            setOnClickListener { Scheduler.scanNow(this@MainActivity); refresh() }
        })
        col.addView(TextView(this).apply {
            setPadding(0, pad, 0, 0)
            text = "Muhim: telefonning o'z «Qo'ng'iroqlarni avtomatik yozish» funksiyasi " +
                "yoqilgan bo'lishi kerak (Telefon → Sozlamalar → Qo'ng'iroqlarni yozish → " +
                "Avtomatik → Barcha qo'ng'iroqlar). CallRec yozilgan faylni topib serverga yuboradi."
        })
        setContentView(ScrollView(this).apply { addView(col) })
    }

    override fun onResume() {
        super.onResume()
        val p = Prefs(this)
        if (!p.registered) {
            startActivity(Intent(this, RegisterActivity::class.java))
            return
        }
        Scheduler.ensure(this)
        refresh()
    }

    override fun onRequestPermissionsResult(code: Int, p: Array<out String>, r: IntArray) {
        super.onRequestPermissionsResult(code, p, r)
        refresh()
    }

    private fun granted(perm: String) =
        ContextCompat.checkSelfPermission(this, perm) == PackageManager.PERMISSION_GRANTED

    @SuppressLint("BatteryLife")
    private fun askBatteryExemption() {
        startActivity(
            Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:$packageName"))
        )
    }

    private fun refresh() {
        val p = Prefs(this)
        val fmt = SimpleDateFormat("dd.MM.yyyy HH:mm", Locale.getDefault())
        val missingPerms = perms.filterNot(::granted).map { it.substringAfterLast('.') }
        val battery = (getSystemService(POWER_SERVICE) as PowerManager)
            .isIgnoringBatteryOptimizations(packageName)
        status.text = buildString {
            appendLine("Papka: ${p.folder}")
            appendLine("Server: ${p.server}")
            appendLine("Rozilik: ${fmt.format(Date(p.consentAt))}")
            appendLine()
            appendLine(if (missingPerms.isEmpty()) "Ruxsatlar: hammasi berilgan" else "Ruxsat YO'Q: $missingPerms")
            appendLine(if (battery) "Batareya cheklovi: o'chirilgan" else "Batareya cheklovi: YOQILGAN (o'chiring)")
            appendLine("Yuborilishi kutilayotgan: ${UploadQueue.size(this@MainActivity)}")
            appendLine("Yozuvi topilmagan qo'ng'iroqlar: ${p.missingCount}")
            appendLine("Oxirgi yuborish: ${if (p.lastUploadAt > 0) fmt.format(Date(p.lastUploadAt)) else "—"}")
            if (p.lastError.isNotEmpty()) appendLine("Oxirgi xato: ${p.lastError}")
        }
    }
}
