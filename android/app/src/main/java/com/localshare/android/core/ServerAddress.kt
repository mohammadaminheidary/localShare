package com.localshare.android.core

import org.json.JSONObject
import java.net.URI

data class PairingQr(
    val baseUrl: String,
    val sessionId: String,
    val token: String,
)

object ServerAddress {
    fun normalize(input: String): String {
        val value = input.trim().removeSuffix("/")
        val uri = runCatching { URI(value) }.getOrElse { throw IllegalArgumentException("Enter a valid server address") }
        require(uri.scheme.equals("http", ignoreCase = true)) { "Use an http:// LAN address" }
        require(uri.userInfo == null && uri.rawQuery == null && uri.rawFragment == null) { "Address must not contain credentials or query parameters" }
        require(uri.rawPath.isNullOrEmpty() || uri.rawPath == "/") { "Enter the server base address without a path" }
        val host = uri.host ?: throw IllegalArgumentException("Server address must include an IPv4 host")
        require(isPrivateIpv4(host) || host.equals("localhost", true) || host == "10.0.2.2") {
            "Use a private LAN IPv4 address"
        }
        val port = uri.port.takeIf { it != -1 } ?: 80
        require(port in 1..65535) { "Server port is invalid" }
        return "http://$host:$port"
    }

    fun parseQr(raw: String): PairingQr {
        val json = runCatching { JSONObject(raw) }.getOrElse { throw IllegalArgumentException("This QR code is not a LocalShare pairing code") }
        require(json.optString("service") == "LocalShare" && json.optInt("version", -1) == 1) {
            "Unsupported LocalShare pairing code"
        }
        val host = json.optString("host")
        require(isPrivateIpv4(host)) { "Pairing code does not contain a private IPv4 address" }
        val port = json.optInt("port", -1)
        require(port in 1..65535) { "Pairing code has an invalid port" }
        val sessionId = json.optString("session_id")
        require(Regex("^[0-9a-f]{32}$").matches(sessionId)) { "Pairing code has an invalid session" }
        val token = json.optString("token")
        require(Regex("^[A-Za-z0-9_-]{32,128}$").matches(token)) { "Pairing code has an invalid token" }
        return PairingQr("http://$host:$port", sessionId, token)
    }

    private fun isPrivateIpv4(value: String): Boolean {
        val parts = value.split('.')
        if (parts.size != 4 || parts.any { part -> part.isEmpty() || part.length > 3 || part.any { character -> !character.isDigit() } }) return false
        val octets = parts.map { it.toIntOrNull() ?: return false }
        if (octets.any { it !in 0..255 }) return false
        if (parts.indices.any { parts[it] != octets[it].toString() }) return false
        return octets[0] == 10 ||
            (octets[0] == 172 && octets[1] in 16..31) ||
            (octets[0] == 192 && octets[1] == 168)
    }
}
