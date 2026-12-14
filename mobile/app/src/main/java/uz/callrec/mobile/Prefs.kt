package uz.callrec.mobile

import android.content.Context
import android.content.SharedPreferences
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey

/** Sozlamalar shifrlangan holda saqlanadi (token shu yerda). */
class Prefs(context: Context) {
    private val sp: SharedPreferences = EncryptedSharedPreferences.create(
        context,
        "callrec_secure",
        MasterKey.Builder(context).setKeyScheme(MasterKey.KeyScheme.AES256_GCM).build(),
        EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
        EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM,
    )

    var server: String
        get() = sp.getString("server", "") ?: ""
        set(v) = sp.edit().putString("server", v.trimEnd('/')).apply()
    var token: String
        get() = sp.getString("token", "") ?: ""
        set(v) = sp.edit().putString("token", v).apply()
    var folder: String
        get() = sp.getString("folder", "") ?: ""
        set(v) = sp.edit().putString("folder", v).apply()

    /** Rozilik berilgan vaqt (ms). Undan oldingi qo'ng'iroqlar HECH QACHON yuborilmaydi. */
    var consentAt: Long
        get() = sp.getLong("consent_at", 0)
        set(v) = sp.edit().putLong("consent_at", v).apply()

    /** Shu vaqtgacha bo'lgan qo'ng'iroqlar ko'rib chiqilgan (ms). */
    var scannedUntil: Long
        get() = sp.getLong("scanned_until", 0)
        set(v) = sp.edit().putLong("scanned_until", v).apply()

    var lastUploadAt: Long
        get() = sp.getLong("last_upload_at", 0)
        set(v) = sp.edit().putLong("last_upload_at", v).apply()
    var missingCount: Int
        get() = sp.getInt("missing_count", 0)
        set(v) = sp.edit().putInt("missing_count", v).apply()
    var lastError: String
        get() = sp.getString("last_error", "") ?: ""
        set(v) = sp.edit().putString("last_error", v).apply()

    val registered: Boolean get() = token.isNotEmpty() && server.isNotEmpty()
}
