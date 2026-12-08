package com.localshare.android.data

import android.content.ContentResolver
import android.net.Uri
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody
import okio.BufferedSink
import org.json.JSONObject
import java.io.IOException
import java.util.concurrent.TimeUnit
import kotlin.coroutines.coroutineContext

class LocalShareApi(private val resolver: ContentResolver) {
    private val client = OkHttpClient.Builder()
        .connectTimeout(5, TimeUnit.SECONDS)
        .readTimeout(0, TimeUnit.SECONDS)
        .writeTimeout(0, TimeUnit.SECONDS)
        .followRedirects(false)
        .followSslRedirects(false)
        .build()

    suspend fun health(baseUrl: String) = withContext(Dispatchers.IO) {
        val request = Request.Builder().url("$baseUrl/api/health").get().build()
        client.newCall(request).execute().use { response ->
            val json = response.jsonOrThrow()
            require(json.optString("status") == "ok" && json.optString("service") == "LocalShare") {
                "Server returned an unexpected health response"
            }
        }
    }

    suspend fun requestPairing(baseUrl: String, sessionId: String, token: String, deviceName: String): PairingRequest = withContext(Dispatchers.IO) {
        val body = JSONObject()
            .put("session_id", sessionId)
            .put("token", token)
            .put("device_name", deviceName)
            .put("platform", "Android")
            .toString()
            .toRequestBody(JSON)
        val request = Request.Builder().url("$baseUrl/api/pairing/request").post(body).build()
        client.newCall(request).execute().use { response ->
            val json = response.jsonOrThrow()
            PairingRequest(
                requestId = json.getString("request_id"),
                requestToken = json.getString("request_token"),
                expiresInSeconds = json.getInt("expires_in"),
            )
        }
    }

    suspend fun pairingStatus(baseUrl: String, pairing: PairingRequest): PairingStatus = withContext(Dispatchers.IO) {
        val request = Request.Builder()
            .url("$baseUrl/api/pairing/requests/${pairing.requestId}/status")
            .header("Authorization", "Bearer ${pairing.requestToken}")
            .get().build()
        client.newCall(request).execute().use { response ->
            val json = response.jsonOrThrow()
            when (json.getString("status")) {
                "pending" -> PairingStatus.Pending
                "rejected" -> PairingStatus.Rejected
                "approved" -> PairingStatus.Approved(
                    ApprovedDevice(json.getString("device_id"), json.getString("access_token")),
                )
                else -> throw IOException("Unexpected pairing status")
            }
        }
    }

    suspend fun listFiles(baseUrl: String, deviceToken: String): List<ServerFile> = withContext(Dispatchers.IO) {
        val request = Request.Builder().url("$baseUrl/api/files").authorized(deviceToken).get().build()
        client.newCall(request).execute().use { response ->
            val items = response.jsonOrThrow().getJSONArray("files")
            (0 until items.length()).map { index ->
                val item = items.getJSONObject(index)
                val id = item.getString("id")
                val size = item.getLong("size")
                if (!Regex("^[0-9a-f]{32}$").matches(id) || size < 0) {
                    throw IOException("Server returned invalid file metadata")
                }
                ServerFile(
                    id = id,
                    name = item.getString("name"),
                    suffix = item.optString("suffix"),
                    size = size,
                    uploadedAt = item.optString("uploaded_at").takeIf(String::isNotBlank),
                )
            }
        }
    }

    suspend fun upload(
        baseUrl: String,
        deviceToken: String,
        uri: Uri,
        fileName: String,
        totalBytes: Long,
        progress: (Long) -> Unit,
    ) = withContext(Dispatchers.IO) {
        val streamBody = object : RequestBody() {
            override fun contentType() = "application/octet-stream".toMediaType()
            override fun contentLength() = totalBytes.takeIf { it > 0 } ?: -1L
            override fun isOneShot() = true
            override fun writeTo(sink: BufferedSink) {
                val input = resolver.openInputStream(uri) ?: throw IOException("Cannot read selected file")
                input.use {
                    val buffer = ByteArray(DEFAULT_BUFFER_SIZE)
                    var copied = 0L
                    while (true) {
                        val count = it.read(buffer)
                        if (count < 0) break
                        sink.write(buffer, 0, count)
                        copied += count
                        progress(copied)
                    }
                }
            }
        }
        val multipart = MultipartBody.Builder().setType(MultipartBody.FORM)
            .addFormDataPart("file", fileName, streamBody)
            .build()
        val request = Request.Builder().url("$baseUrl/api/files/upload").authorized(deviceToken).post(multipart).build()
        client.newCall(request).execute().use { response -> response.jsonOrThrow() }
    }

    suspend fun download(
        baseUrl: String,
        deviceToken: String,
        file: ServerFile,
        destination: Uri,
        progress: (Long) -> Unit,
    ) = withContext(Dispatchers.IO) {
        val transferJob = coroutineContext[Job]
        val request = Request.Builder().url("$baseUrl/api/files/download/${file.id}").authorized(deviceToken).get().build()
        client.newCall(request).execute().use { response ->
            if (!response.isSuccessful) response.jsonOrThrow()
            val body = response.body ?: throw IOException("Download returned an empty response")
            resolver.openOutputStream(destination, "w")?.use { output ->
                body.byteStream().use { input ->
                    val buffer = ByteArray(DEFAULT_BUFFER_SIZE)
                    var copied = 0L
                    while (true) {
                        transferJob?.ensureActive()
                        val count = input.read(buffer)
                        if (count < 0) break
                        output.write(buffer, 0, count)
                        copied += count
                        progress(copied)
                    }
                    output.flush()
                    if (copied != file.size) throw IOException("Downloaded size did not match the file listing")
                }
            } ?: throw IOException("Cannot open destination for writing")
        }
    }

    private fun Request.Builder.authorized(token: String) = header("Authorization", "Bearer $token")

    private fun okhttp3.Response.jsonOrThrow(): JSONObject {
        val bodyText = body?.string().orEmpty()
        if (!isSuccessful) {
            val message = runCatching { JSONObject(bodyText).optString("detail") }.getOrNull()
                ?.takeIf(String::isNotBlank) ?: "Server request failed ($code)"
            throw ApiException(code, message)
        }
        return runCatching { JSONObject(bodyText) }.getOrElse { throw IOException("Server returned an invalid response") }
    }

    private fun String.toRequestBody() = toRequestBody(JSON)

    companion object {
        private val JSON = "application/json; charset=utf-8".toMediaType()
    }
}

sealed interface PairingStatus {
    data object Pending : PairingStatus
    data object Rejected : PairingStatus
    data class Approved(val device: ApprovedDevice) : PairingStatus
}
