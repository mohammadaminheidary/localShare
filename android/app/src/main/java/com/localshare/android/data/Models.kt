package com.localshare.android.data

data class ServerFile(
    val id: String,
    val name: String,
    val suffix: String,
    val size: Long,
    val uploadedAt: String?,
)

data class PairingRequest(
    val requestId: String,
    val requestToken: String,
    val expiresInSeconds: Int,
)

data class ApprovedDevice(val deviceId: String, val accessToken: String)

enum class TransferStatus { QUEUED, ACTIVE, COMPLETED, FAILED }

data class Transfer(
    val id: String,
    val name: String,
    val totalBytes: Long,
    val transferredBytes: Long = 0,
    val status: TransferStatus = TransferStatus.QUEUED,
    val error: String? = null,
    val direction: String,
) {
    val progress: Float get() = if (totalBytes <= 0) 0f else (transferredBytes.toFloat() / totalBytes).coerceIn(0f, 1f)
}

class ApiException(val statusCode: Int, message: String) : Exception(message)
