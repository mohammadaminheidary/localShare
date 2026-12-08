package com.localshare.android.ui

import android.app.Application
import android.net.Uri
import androidx.documentfile.provider.DocumentFile
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.localshare.android.core.PairingQr
import com.localshare.android.core.ServerAddress
import com.localshare.android.data.ApiException
import com.localshare.android.data.LocalShareRepository
import com.localshare.android.data.PairingRequest
import com.localshare.android.data.PairingStatus
import com.localshare.android.data.PickedFile
import com.localshare.android.data.ServerFile
import com.localshare.android.data.Transfer
import com.localshare.android.data.TransferStatus
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.util.UUID

enum class ConnectionState { DISCONNECTED, CONNECTING, CONNECTED, SERVER_ERROR }
enum class PairingUiState { NOT_PAIRED, WAITING, APPROVED, REJECTED, EXPIRED }

data class AppUiState(
    val address: String = "",
    val connection: ConnectionState = ConnectionState.DISCONNECTED,
    val paired: Boolean = false,
    val deviceId: String? = null,
    val deviceName: String = "Android device",
    val pairing: PairingUiState = PairingUiState.NOT_PAIRED,
    val files: List<ServerFile> = emptyList(),
    val transfers: List<Transfer> = emptyList(),
    val message: String? = null,
    val busy: Boolean = false,
)

class AppViewModel(application: Application) : AndroidViewModel(application) {
    private val repository = LocalShareRepository(application)
    private val _state = MutableStateFlow(
        AppUiState(
            address = repository.baseUrl,
            paired = repository.deviceToken != null,
            deviceId = repository.deviceId,
            deviceName = deviceName(),
            pairing = if (repository.deviceToken != null) PairingUiState.APPROVED else PairingUiState.NOT_PAIRED,
        ),
    )
    val state: StateFlow<AppUiState> = _state.asStateFlow()
    private var pollingJob: Job? = null
    private val queuedWork = ArrayDeque<TransferWork>()
    private val workById = mutableMapOf<String, TransferWork>()
    private var processingQueue = false

    init { if (_state.value.address.isNotBlank()) connect(_state.value.address) }

    fun connect(address: String) {
        val normalized = try { ServerAddress.normalize(address) } catch (error: Exception) {
            _state.update { it.copy(connection = ConnectionState.SERVER_ERROR, message = error.message) }
            return
        }
        if (repository.deviceToken != null && repository.pairedAddress != normalized) {
            repository.clearDevice()
            _state.update { it.copy(paired = false, deviceId = null, pairing = PairingUiState.NOT_PAIRED, files = emptyList()) }
        }
        repository.baseUrl = normalized
        _state.update { it.copy(address = normalized, connection = ConnectionState.CONNECTING, message = null) }
        viewModelScope.launch {
            try {
                repository.health(normalized)
                _state.update { it.copy(connection = ConnectionState.CONNECTED, message = null) }
                refreshFiles()
            } catch (error: Exception) {
                _state.update { it.copy(connection = ConnectionState.SERVER_ERROR, message = error.userMessage()) }
            }
        }
    }

    fun refreshFiles() {
        val token = repository.deviceToken
        val address = _state.value.address
        if (token == null || address.isBlank()) return
        viewModelScope.launch {
            try {
                val files = repository.files(address, token)
                _state.update { it.copy(files = files, message = null) }
            } catch (error: Exception) {
                handleProtectedError(error)
            }
        }
    }

    fun pairFromQr(qr: PairingQr) {
        pollingJob?.cancel()
        if (repository.deviceToken != null && repository.pairedAddress != qr.baseUrl) repository.clearDevice()
        _state.update { it.copy(address = qr.baseUrl, connection = ConnectionState.CONNECTING, paired = repository.deviceToken != null, deviceId = repository.deviceId, pairing = PairingUiState.WAITING, message = "Connecting to the pairing server…") }
        repository.baseUrl = qr.baseUrl
        pollingJob = viewModelScope.launch {
            try {
                repository.health(qr.baseUrl)
                _state.update { it.copy(connection = ConnectionState.CONNECTED) }
                val pairing = repository.requestPairing(qr.baseUrl, qr.sessionId, qr.token, deviceName())
                pollForApproval(qr.baseUrl, pairing)
            } catch (error: Exception) {
                _state.update { it.copy(pairing = PairingUiState.EXPIRED, message = error.userMessage()) }
            }
        }
    }

    private suspend fun pollForApproval(address: String, pairing: PairingRequest) {
        val endAt = System.currentTimeMillis() + pairing.expiresInSeconds * 1000L
        while (System.currentTimeMillis() < endAt) {
            try {
                when (val status = repository.pairingStatus(address, pairing)) {
                    PairingStatus.Pending -> delay(2_000)
                    PairingStatus.Rejected -> {
                        _state.update { it.copy(pairing = PairingUiState.REJECTED, message = "Pairing request was rejected on the Windows dashboard.") }
                        return
                    }
                    is PairingStatus.Approved -> {
                        repository.saveApprovedDevice(status.device.deviceId, status.device.accessToken, address)
                        _state.update { it.copy(paired = true, deviceId = status.device.deviceId, deviceName = deviceName(), pairing = PairingUiState.APPROVED, message = "This device is paired.") }
                        refreshFiles()
                        return
                    }
                }
            } catch (error: ApiException) {
                if (error.statusCode == 410) {
                    _state.update { it.copy(pairing = PairingUiState.EXPIRED, message = "Pairing request expired. Scan a new QR code.") }
                    return
                }
                throw error
            }
        }
        _state.update { it.copy(pairing = PairingUiState.EXPIRED, message = "Pairing request expired. Scan a new QR code.") }
    }

    fun cancelPairing() {
        pollingJob?.cancel()
        _state.update { it.copy(pairing = PairingUiState.NOT_PAIRED, message = "Pairing was stopped.") }
    }

    fun enqueueUploads(files: List<PickedFile>) {
        files.forEach { file ->
            val id = UUID.randomUUID().toString()
            addTransfer(TransferWork(id, file.name, file.size.coerceAtLeast(0), "Upload") { report ->
                val token = requireToken()
                repository.upload(_state.value.address, token, file, report)
                refreshFiles()
            })
        }
    }

    fun enqueueDownload(file: ServerFile, folder: Uri) {
        val id = UUID.randomUUID().toString()
        var created: DocumentFile? = null
        addTransfer(
            TransferWork(id, file.name, file.size, "Download", { report ->
                val token = requireToken()
                created = repository.createDownload(folder, file) ?: error("Could not create a destination file")
                repository.download(_state.value.address, token, file, created!!.uri, report)
            }) { created?.delete() },
        )
    }

    fun retry(id: String) {
        val transfer = _state.value.transfers.firstOrNull { it.id == id } ?: return
        val work = workById[id] ?: return
        if (transfer.status != TransferStatus.FAILED) return
        work.cleanup()
        updateTransfer(id) { it.copy(status = TransferStatus.QUEUED, transferredBytes = 0, error = null) }
        queuedWork.addLast(work)
        processQueue()
    }

    private fun addTransfer(work: TransferWork) {
        workById[work.id] = work
        _state.update { it.copy(transfers = listOf(Transfer(work.id, work.name, work.size, direction = work.direction)) + it.transfers) }
        queuedWork.addLast(work)
        processQueue()
    }

    private fun processQueue() {
        if (processingQueue) return
        processingQueue = true
        viewModelScope.launch {
            while (queuedWork.isNotEmpty()) {
                val work = queuedWork.removeFirst()
                updateTransfer(work.id) { it.copy(status = TransferStatus.ACTIVE, error = null) }
                try {
                    work.action { bytes -> updateTransfer(work.id) { it.copy(transferredBytes = bytes) } }
                    updateTransfer(work.id) { it.copy(status = TransferStatus.COMPLETED, transferredBytes = work.size.takeIf { size -> size > 0 } ?: it.transferredBytes) }
                } catch (error: Exception) {
                    work.cleanup()
                    handleProtectedError(error)
                    updateTransfer(work.id) { it.copy(status = TransferStatus.FAILED, error = error.userMessage()) }
                }
            }
            processingQueue = false
        }
    }

    private fun updateTransfer(id: String, transform: (Transfer) -> Transfer) {
        _state.update { state -> state.copy(transfers = state.transfers.map { if (it.id == id) transform(it) else it }) }
    }

    private fun requireToken() = repository.deviceToken ?: error("Pair this device before transferring files")

    private fun handleProtectedError(error: Exception) {
        if (error is ApiException && error.statusCode == 401) {
            repository.clearDevice()
            _state.update { it.copy(paired = false, deviceId = null, pairing = PairingUiState.NOT_PAIRED, files = emptyList(), message = "This device was revoked or its token is invalid. Pair it again.") }
        } else {
            _state.update { it.copy(message = error.userMessage()) }
        }
    }

    private fun deviceName(): String {
        val manufacturer = android.os.Build.MANUFACTURER.orEmpty().replaceFirstChar { it.uppercase() }
        val model = android.os.Build.MODEL.orEmpty()
        return if (model.startsWith(manufacturer, true)) model.take(80) else "$manufacturer $model".trim().take(80)
    }

    private fun Exception.userMessage(): String = when (this) {
        is ApiException -> message ?: "Server request failed ($statusCode)"
        is java.net.UnknownHostException -> "Server address could not be found. Check the IP and Wi-Fi connection."
        is java.net.ConnectException -> "Could not connect to the server. Check the address and Windows Firewall."
        is java.net.SocketTimeoutException -> "The server took too long to respond."
        else -> message ?: "The operation failed."
    }

    private data class TransferWork(
        val id: String,
        val name: String,
        val size: Long,
        val direction: String,
        val action: suspend (reportProgress: (Long) -> Unit) -> Unit,
        val cleanup: () -> Unit = {},
    )
}
