package com.localshare.android.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class ServerAddressTest {
    @Test
    fun normalizesPrivateLanAddress() {
        assertEquals("http://192.168.1.100:8765", ServerAddress.normalize("http://192.168.1.100:8765/"))
    }

    @Test
    fun rejectsPublicHosts() {
        assertThrows(IllegalArgumentException::class.java) { ServerAddress.normalize("http://8.8.8.8:8765") }
    }

    @Test
    fun rejectsHttpsUntilBackendSupportsIt() {
        assertThrows(IllegalArgumentException::class.java) { ServerAddress.normalize("https://192.168.1.100:8765") }
    }

    @Test
    fun acceptsAndroidEmulatorHost() {
        assertEquals("http://10.0.2.2:8765", ServerAddress.normalize("http://10.0.2.2:8765"))
    }
}
