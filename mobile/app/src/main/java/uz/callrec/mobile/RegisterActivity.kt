package uz.callrec.mobile

import android.os.Build
import android.os.Bundle
import android.text.InputType
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import kotlin.concurrent.thread

/** Bir martalik ro'yxatdan o'tish: server, F.I.Sh., admin kaliti va rozilik. */
class RegisterActivity : AppCompatActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        title = "CallRec — ro'yxatdan o'tish"
        val pad = (16 * resources.displayMetrics.density).toInt()
        val col = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(pad, pad, pad, pad)
        }
        fun field(hint: String, type: Int = InputType.TYPE_CLASS_TEXT) =
            EditText(this).apply { this.hint = hint; inputType = type; col.addView(this) }

        val server = field("Server manzili (https://...)", InputType.TYPE_TEXT_VARIATION_URI)
        // Sinov APK'da mahalliy serverni oldindan yozib qo'yamiz.
        server.setText(if (BuildConfig.DEBUG) BuildConfig.DEV_SERVER else "https://")
        val name = field("F.I.Sh. (shu nom bilan papka ochiladi)")
        val key = field(
            "Admin kaliti",
            InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
        )
        col.addView(TextView(this).apply {
            text = "Rozilik"
            textSize = 18f
            setPadding(0, pad, 0, pad / 2)
        })
        col.addView(TextView(this).apply { text = Api.CONSENT_TEXT })
        val consent = CheckBox(this).apply {
            text = "Roziman"
            col.addView(this)
        }
        val button = Button(this).apply { text = "Ro'yxatdan o'tish"; col.addView(this) }

        button.setOnClickListener {
            val s = server.text.toString().trim().trimEnd('/')
            val n = name.text.toString().trim()
            val k = key.text.toString()
            when {
                !validServer(s) -> toast(
                    if (BuildConfig.DEBUG) "Server manzili http:// yoki https:// bilan boshlanishi kerak"
                    else "Server manzili https:// bilan boshlanishi kerak"
                )
                n.length < 2 -> toast("F.I.Sh. ni kiriting")
                k.isEmpty() -> toast("Admin kalitini kiriting")
                !consent.isChecked -> toast("Davom etish uchun rozilikni tasdiqlang")
                else -> submit(s, n, k, button)
            }
        }
        setContentView(ScrollView(this).apply { addView(col) })
    }

    private fun submit(server: String, name: String, key: String, button: Button) {
        button.isEnabled = false
        val device = "${Build.MANUFACTURER} ${Build.MODEL}"
        thread {
            val result = runCatching { Api.register(server, name, device, key) }
            runOnUiThread {
                button.isEnabled = true
                result.onSuccess { r ->
                    val p = Prefs(this)
                    val now = System.currentTimeMillis()
                    p.server = server
                    p.token = r.getString("token")
                    p.folder = r.getString("folder")
                    p.consentAt = now
                    p.scannedUntil = now  // rozilikdan oldingi qo'ng'iroqlar yuborilmaydi
                    Scheduler.ensure(this)
                    toast("Ro'yxatdan o'tdi, papka: ${p.folder}")
                    finish()
                }.onFailure { e -> toast("Xato: ${e.message}") }
            }
        }
    }

    /** Release: faqat https. Sinov APK: mahalliy tarmoq uchun http ham. */
    private fun validServer(s: String): Boolean {
        val okScheme = s.startsWith("https://") || (BuildConfig.DEBUG && s.startsWith("http://"))
        return okScheme && s.substringAfter("://").length >= 4
    }

    private fun toast(msg: String) = Toast.makeText(this, msg, Toast.LENGTH_LONG).show()
}
