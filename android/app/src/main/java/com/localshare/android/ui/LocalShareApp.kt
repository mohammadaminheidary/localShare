package com.localshare.android.ui

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CloudUpload
import androidx.compose.material.icons.filled.Folder
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.SyncAlt
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import kotlinx.coroutines.launch
import com.localshare.android.core.ServerAddress
import com.localshare.android.data.ServerFile
import com.localshare.android.data.TransferStatus
import java.text.DateFormat
import java.util.Date

private data class Destination(val route: String, val label: String, val icon: androidx.compose.ui.graphics.vector.ImageVector)
private val destinations = listOf(
    Destination("home", "Home", Icons.Default.Home),
    Destination("files", "Files", Icons.Default.Folder),
    Destination("transfers", "Transfers", Icons.Default.SyncAlt),
    Destination("settings", "Settings", Icons.Default.Settings),
)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun LocalShareApp(model: AppViewModel) {
    val state by model.state.collectAsState()
    val nav = rememberNavController()
    val backStack by nav.currentBackStackEntryAsState()
    val snackbar = remember { SnackbarHostState() }
    val scope = rememberCoroutineScope()
    val context = LocalContext.current
    val uploadPicker = rememberLauncherForActivityResult(ActivityResultContracts.OpenMultipleDocuments()) { uris ->
        if (uris.isNotEmpty()) model.enqueueUploads(uris.map(model::pickedFile))
    }
    var pendingDownloads by remember { mutableStateOf<List<ServerFile>>(emptyList()) }
    val folderPicker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocumentTree()) { folder ->
        val files = pendingDownloads
        pendingDownloads = emptyList()
        if (folder != null && files.isNotEmpty()) {
            runCatching { context.contentResolver.takePersistableUriPermission(folder, android.content.Intent.FLAG_GRANT_READ_URI_PERMISSION or android.content.Intent.FLAG_GRANT_WRITE_URI_PERMISSION) }
            files.forEach { model.enqueueDownload(it, folder) }
            nav.navigate("transfers")
        }
    }
    LaunchedEffect(state.message) { state.message?.let { snackbar.showSnackbar(it) } }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Column { Text("LocalShare", fontWeight = FontWeight.Bold); Text("Private file transfer over your LAN", style = MaterialTheme.typography.labelSmall) } },
                actions = { Text(connectionLabel(state.connection), style = MaterialTheme.typography.labelMedium, modifier = Modifier.padding(end = 16.dp)) },
            )
        },
        bottomBar = {
            NavigationBar {
                destinations.forEach { item ->
                    NavigationBarItem(
                        selected = backStack?.destination?.route == item.route,
                        onClick = { nav.navigate(item.route) { popUpTo(nav.graph.findStartDestination().id) { saveState = true }; launchSingleTop = true; restoreState = true } },
                        icon = { androidx.compose.material3.Icon(item.icon, contentDescription = null) },
                        label = { Text(item.label) },
                    )
                }
            }
        },
        snackbarHost = { SnackbarHost(snackbar) },
    ) { padding ->
        NavHost(navController = nav, startDestination = "home", modifier = Modifier.padding(padding)) {
            composable("home") {
                HomeScreen(
                    state = state,
                    onConnect = model::connect,
                    onScan = { nav.navigate("scan") },
                    onFiles = { nav.navigate("files") },
                    onUpload = { uploadPicker.launch(arrayOf("*/*")) },
                    onRefresh = model::refreshFiles,
                )
            }
            composable("files") {
                FilesScreen(
                    files = state.files,
                    paired = state.paired,
                    onRefresh = model::refreshFiles,
                    onUpload = { uploadPicker.launch(arrayOf("*/*")) },
                    onDownload = { files -> pendingDownloads = files; folderPicker.launch(null) },
                )
            }
            composable("transfers") { TransfersScreen(state.transfers, model::retry) }
            composable("settings") {
                SettingsScreen(state, model::connect, onScan = { nav.navigate("scan") })
            }
            composable("scan") {
                QrScannerScreen(
                    onQr = { raw ->
                        try {
                            val qr = ServerAddress.parseQr(raw)
                            model.pairFromQr(qr)
                            nav.popBackStack()
                        } catch (error: Exception) {
                            scope.launch { snackbar.showSnackbar(error.message ?: "Invalid LocalShare QR code") }
                        }
                    },
                    onBack = { nav.popBackStack() },
                )
            }
        }
    }
}

@Composable
private fun HomeScreen(
    state: AppUiState,
    onConnect: (String) -> Unit,
    onScan: () -> Unit,
    onFiles: () -> Unit,
    onUpload: () -> Unit,
    onRefresh: () -> Unit,
) {
    var address by rememberSaveable(state.address) { mutableStateOf(state.address) }
    Column(Modifier.fillMaxSize().padding(20.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
        Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)) {
            Column(Modifier.padding(20.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("Connection", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.SemiBold)
                Text(connectionLabel(state.connection), color = statusColor(state.connection))
                OutlinedTextField(
                    value = address,
                    onValueChange = { address = it },
                    label = { Text("Windows server address") },
                    placeholder = { Text("http://192.168.1.100:8765") },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
                    modifier = Modifier.fillMaxWidth(),
                )
                Button(onClick = { onConnect(address) }, enabled = state.connection != ConnectionState.CONNECTING) {
                    if (state.connection == ConnectionState.CONNECTING) CircularProgressIndicator(Modifier.height(18.dp), strokeWidth = 2.dp)
                    else Text("Check connection")
                }
            }
        }
        Card {
            Column(Modifier.padding(20.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("This device", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.SemiBold)
                    Text(if (state.paired) "${state.deviceName} · paired" else pairingLabel(state.pairing))
                if (!state.paired) {
                    Text("Scan a QR code from the LocalShare Windows dashboard. The device only connects after you approve it there.", style = MaterialTheme.typography.bodyMedium)
                    Button(onClick = onScan, enabled = state.connection == ConnectionState.CONNECTED) { Text("Scan pairing QR") }
                } else {
                    Text("${state.files.size} server files available")
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Button(onClick = onFiles) { Text("Receive files") }
                        OutlinedButton(onClick = onUpload) { androidx.compose.material3.Icon(Icons.Default.CloudUpload, null); Text("Send files") }
                    }
                    TextButton(onClick = onFiles) { Text("Browse server files") }
                    TextButton(onClick = onRefresh) { Text("Refresh files") }
                }
            }
        }
        Spacer(Modifier.height(2.dp))
        Text("Transfers are sent directly to your LocalShare server over the local network.", style = MaterialTheme.typography.bodySmall)
    }
}

@Composable
private fun FilesScreen(files: List<ServerFile>, paired: Boolean, onRefresh: () -> Unit, onUpload: () -> Unit, onDownload: (List<ServerFile>) -> Unit) {
    var search by rememberSaveable { mutableStateOf("") }
    var newestFirst by rememberSaveable { mutableStateOf(true) }
    val selected = remember { mutableStateListOf<String>() }
    val visible = remember(files, search, newestFirst) {
        val filtered = files.filter { it.name.contains(search, ignoreCase = true) }
        if (newestFirst) filtered.sortedByDescending { it.uploadedAt.orEmpty() } else filtered.sortedBy { it.name.lowercase() }
    }
    Column(Modifier.fillMaxSize().padding(horizontal = 16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
            Text("Server files", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
            TextButton(onClick = onRefresh, enabled = paired) { Text("Refresh") }
        }
        OutlinedTextField(search, { search = it }, label = { Text("Search files") }, singleLine = true, modifier = Modifier.fillMaxWidth())
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            FilterChip(selected = newestFirst, onClick = { newestFirst = true }, label = { Text("Recent") })
            FilterChip(selected = !newestFirst, onClick = { newestFirst = false }, label = { Text("Name") })
            Spacer(Modifier.weight(1f))
            if (selected.isNotEmpty()) OutlinedButton(onClick = { onDownload(files.filter { it.id in selected }) }, enabled = paired) { Text("Download ${selected.size}") }
            OutlinedButton(onClick = onUpload) { Text("Upload") }
        }
        when {
            !paired -> EmptyMessage("Pair this phone from Home to browse server files.")
            visible.isEmpty() -> EmptyMessage(if (files.isEmpty()) "No files have been uploaded yet." else "No files match your search.")
            else -> LazyColumn(contentPadding = PaddingValues(bottom = 16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                items(visible, key = { it.id }) { file ->
                    Card {
                        Row(Modifier.fillMaxWidth().padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
                            Column(Modifier.weight(1f)) {
                                Text(file.name, fontWeight = FontWeight.Medium)
                                Text("${humanSize(file.size)} · ${file.uploadedAt?.let(::formatDate) ?: "Date unavailable"}", style = MaterialTheme.typography.bodySmall)
                            }
                            androidx.compose.material3.Checkbox(checked = file.id in selected, onCheckedChange = { checked ->
                                if (checked && file.id !in selected) selected.add(file.id)
                                else selected.remove(file.id)
                            })
                            TextButton(onClick = { onDownload(listOf(file)) }) { Text("Download") }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun TransfersScreen(transfers: List<com.localshare.android.data.Transfer>, onRetry: (String) -> Unit) {
    val active = transfers.filter { it.status == TransferStatus.ACTIVE || it.status == TransferStatus.QUEUED }
    val completed = transfers.filter { it.status == TransferStatus.COMPLETED }
    val failed = transfers.filter { it.status == TransferStatus.FAILED }
    LazyColumn(Modifier.fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item { Text("Transfers", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold) }
        if (transfers.isEmpty()) item { EmptyMessage("Transfers will appear here when you send or receive files.") }
        if (active.isNotEmpty()) item { Text("Active", style = MaterialTheme.typography.titleMedium) }
        items(active, key = { it.id }) { transfer -> TransferCard(transfer, null) }
        if (completed.isNotEmpty()) item { Text("Completed", style = MaterialTheme.typography.titleMedium) }
        items(completed, key = { it.id }) { transfer -> TransferCard(transfer, null) }
        if (failed.isNotEmpty()) item { Text("Failed", style = MaterialTheme.typography.titleMedium) }
        items(failed, key = { it.id }) { transfer -> TransferCard(transfer, { onRetry(transfer.id) }) }
    }
}

@Composable
private fun TransferCard(transfer: com.localshare.android.data.Transfer, onRetry: (() -> Unit)?) {
    Card {
        Column(Modifier.fillMaxWidth().padding(14.dp), verticalArrangement = Arrangement.spacedBy(7.dp)) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Text(transfer.name, fontWeight = FontWeight.Medium)
                Text(transfer.direction, style = MaterialTheme.typography.labelMedium)
            }
            val sizeText = if (transfer.totalBytes > 0) "${humanSize(transfer.transferredBytes)} / ${humanSize(transfer.totalBytes)}" else "${humanSize(transfer.transferredBytes)} transferred · size unavailable"
            Text("$sizeText · ${transfer.status.name.lowercase()}", style = MaterialTheme.typography.bodySmall)
            if (transfer.status == TransferStatus.ACTIVE || transfer.status == TransferStatus.QUEUED) {
                if (transfer.totalBytes > 0) LinearProgressIndicator(progress = { transfer.progress }, modifier = Modifier.fillMaxWidth())
                else LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
            }
            transfer.error?.let { Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall) }
            if (onRetry != null) TextButton(onClick = onRetry) { Text("Retry") }
        }
    }
}

@Composable
private fun SettingsScreen(state: AppUiState, onConnect: (String) -> Unit, onScan: () -> Unit) {
    var address by rememberSaveable(state.address) { mutableStateOf(state.address) }
    Column(Modifier.fillMaxSize().padding(20.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        Text("Connection settings", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
        Text("Enter the LAN IPv4 address displayed by LocalShare on Windows. The address is saved on this phone.")
        OutlinedTextField(address, { address = it }, label = { Text("Server address") }, placeholder = { Text("http://192.168.1.100:8765") }, singleLine = true, modifier = Modifier.fillMaxWidth())
        Button(onClick = { onConnect(address) }) { Text("Save and check") }
        HorizontalDivider()
        Text("Pairing", style = MaterialTheme.typography.titleMedium)
        Text(if (state.paired) "This device is paired with LocalShare." else "No device token is stored on this phone.")
        if (!state.paired) OutlinedButton(onClick = onScan, enabled = state.connection == ConnectionState.CONNECTED) { Text("Scan pairing QR") }
        Text("LAN transfers use HTTP. Use this app only on a trusted local network; HTTP does not encrypt traffic.", style = MaterialTheme.typography.bodySmall)
    }
}

@Composable
private fun EmptyMessage(text: String) {
    Card(Modifier.fillMaxWidth()) { Text(text, Modifier.padding(20.dp), style = MaterialTheme.typography.bodyMedium) }
}

private fun connectionLabel(state: ConnectionState) = when (state) {
    ConnectionState.CONNECTING -> "Connecting"
    ConnectionState.CONNECTED -> "Connected"
    ConnectionState.SERVER_ERROR -> "Server error"
    ConnectionState.DISCONNECTED -> "Disconnected"
}
private fun pairingLabel(state: PairingUiState) = when (state) {
    PairingUiState.NOT_PAIRED -> "Not paired"
    PairingUiState.WAITING -> "Waiting for Windows approval"
    PairingUiState.APPROVED -> "Paired"
    PairingUiState.REJECTED -> "Pairing rejected"
    PairingUiState.EXPIRED -> "Pairing expired"
}
@Composable private fun statusColor(state: ConnectionState) = when (state) {
    ConnectionState.CONNECTED -> MaterialTheme.colorScheme.primary
    ConnectionState.SERVER_ERROR -> MaterialTheme.colorScheme.error
    else -> MaterialTheme.colorScheme.onSurfaceVariant
}
private fun humanSize(bytes: Long): String {
    if (bytes < 1024) return "$bytes B"
    val units = listOf("KB", "MB", "GB", "TB")
    var value = bytes.toDouble()
    var unit = -1
    do { value /= 1024.0; unit++ } while (value >= 1024 && unit < units.lastIndex)
    return "%.1f %s".format(value, units[unit])
}
private fun formatDate(value: String): String = runCatching {
    val instant = java.time.Instant.parse(value)
    DateFormat.getDateTimeInstance(DateFormat.MEDIUM, DateFormat.SHORT).format(Date.from(instant))
}.getOrDefault(value)
