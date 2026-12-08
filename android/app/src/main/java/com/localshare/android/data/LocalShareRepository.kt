package com.localshare.android.data

import android.content.Context
import android.net.Uri
import android.provider.OpenableColumns
import androidx.documentfile.provider.DocumentFile
import com.localshare.android.core.DeviceTokenStore

data class PickedFile(val uri: Uri, val name: String, val size: Long)

class LocalShareRepository(context: Context) {
    private val appContext = context.applicationContext
    private val preferences = appContext.getSharedPreferences("localshare_settings", Context.MODE_PRIVATE)
    private val tokenStore = DeviceTokenStore(appContext)
    private val api = LocalShareApi(appContext.contentResolver)

    var baseUrl: String
        get() = preferences.getString("base_url", "") ?: ""
        set(value) { preferences.edit().putString("base_url", value).apply() }

    var deviceId: String?
        get() = preferences.getString("device_id", null)
        set(value) { preferences.edit().putString("device_id", value).apply() }

    val deviceToken: String? get() = tokenStore.read()
    val pairedAddress: String? get() = preferences.getString("paired_base_url", null)

    fun saveApprovedDevice(id: String, token: String, address: String) {
        tokenStore.save(token)
        deviceId = id
        preferences.edit().putString("paired_base_url", address).apply()
    }

    fun clearDevice() {
        tokenStore.clear()
        deviceId = null
        preferences.edit().remove("paired_base_url").apply()
    }

    suspend fun health(address: String) = api.health(address)
    suspend fun requestPairing(address: String, session: String, token: String, name: String) = api.requestPairing(address, session, token, name)
    suspend fun pairingStatus(address: String, request: PairingRequest) = api.pairingStatus(address, request)
    suspend fun files(address: String, token: String) = api.listFiles(address, token)
    suspend fun upload(address: String, token: String, file: PickedFile, progress: (Long) -> Unit) =
        api.upload(address, token, file.uri, file.name, file.size, progress)
    suspend fun download(address: String, token: String, file: ServerFile, destination: Uri, progress: (Long) -> Unit) =
        api.download(address, token, file, destination, progress)

    fun pickedFile(uri: Uri): PickedFile {
        var name: String? = null
        var size = -1L
        appContext.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE), null, null, null)
            ?.use { cursor ->
                if (cursor.moveToFirst()) {
                    name = cursor.getString(0)
                    if (!cursor.isNull(1)) size = cursor.getLong(1)
                }
            }
        val safeName = (name ?: uri.lastPathSegment ?: "upload").substringAfterLast('/').ifBlank { "upload" }
        if (size < 0) size = appContext.contentResolver.openAssetFileDescriptor(uri, "r")?.use { it.length } ?: -1L
        return PickedFile(uri, safeName, size)
    }

    fun createDownload(folder: Uri, file: ServerFile): DocumentFile? {
        val parent = DocumentFile.fromTreeUri(appContext, folder) ?: return null
        val mime = android.webkit.MimeTypeMap.getSingleton().getMimeTypeFromExtension(file.suffix.removePrefix("."))
            ?: "application/octet-stream"
        return parent.createFile(mime, file.name)
    }
}
