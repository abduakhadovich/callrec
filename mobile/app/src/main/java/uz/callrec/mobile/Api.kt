package uz.callrec.mobile

import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.asRequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import java.io.File
import java.io.IOException
import java.util.concurrent.TimeUnit

/** CallRec serveri bilan aloqa. Barcha chaqiruvlar fon oqimida bajariladi. */
object Api {
    const val CONSENT_VERSION = "2026-12-v1"
    const val CONSENT_TEXT =
        "Ish vaqtidagi mijozlar bilan telefon suhbatlarim sifat nazorati uchun yozib " +
            "olinishi va tashkilot serverida saqlanishiga roziman. Ilova faqat shu " +
            "telefondagi qo'ng'iroq yozuvlarini, mijoz raqami va qo'ng'iroq vaqtini yuboradi."

    private val http = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .writeTimeout(5, TimeUnit.MINUTES)
        .readTimeout(2, TimeUnit.MINUTES)
        .build()

    class ApiError(val code: Int, message: String) : IOException(message)

    private fun call(req: Request): JSONObject {
        http.newCall(req).execute().use { r ->
            val body = r.body?.string().orEmpty()
            if (!r.isSuccessful) {
                val detail = runCatching { JSONObject(body).optString("detail") }.getOrNull()
                throw ApiError(r.code, detail?.ifEmpty { null } ?: "HTTP ${r.code}")
            }
            return JSONObject(body)
        }
    }

    /** Ro'yxatdan o'tish: server operator nomi bilan papka ochadi va token qaytaradi. */
    fun register(server: String, fullName: String, device: String, adminKey: String): JSONObject {
        val json = JSONObject()
            .put("full_name", fullName)
            .put("computer_name", device)
            .put("device_type", "mobile")
            .put("admin_key", adminKey)
            .put("consent", true)
            .put("consent_version", CONSENT_VERSION)
        return call(
            Request.Builder().url("${server.trimEnd('/')}/api/register")
                .post(json.toString().toRequestBody("application/json".toMediaType())).build()
        )
    }

    fun heartbeat(server: String, token: String) {
        call(
            Request.Builder().url("$server/api/heartbeat")
                .header("Authorization", "Bearer $token")
                .post(ByteArray(0).toRequestBody()).build()
        )
    }

    /** Yozuvni yuboradi va server qaytargan sha256/hajmni qaytaradi. */
    fun uploadCall(server: String, token: String, item: QueueItem, audio: File): JSONObject {
        val body = MultipartBody.Builder().setType(MultipartBody.FORM)
            .addFormDataPart("client_call_id", item.callId)
            .addFormDataPart("customer_number", item.number)
            .addFormDataPart("direction", item.direction)
            .addFormDataPart("started_at", item.startedIso)
            .addFormDataPart("duration_sec", item.durationSec.toString())
            .addFormDataPart(
                "file", item.fileName,
                audio.asRequestBody("application/octet-stream".toMediaType())
            )
            .build()
        return call(
            Request.Builder().url("$server/api/mobile/calls")
                .header("Authorization", "Bearer $token")
                .post(body).build()
        )
    }
}
