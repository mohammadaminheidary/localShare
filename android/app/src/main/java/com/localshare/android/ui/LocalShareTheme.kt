package com.localshare.android.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

private val LightColors = lightColorScheme(
    primary = Color(0xFF176B62),
    onPrimary = Color.White,
    secondary = Color(0xFFB55A32),
    background = Color(0xFFF4F7F6),
    surface = Color.White,
    surfaceVariant = Color(0xFFE7EFED),
    error = Color(0xFFB42318),
)
private val DarkColors = darkColorScheme(
    primary = Color(0xFF8AD3C8),
    secondary = Color(0xFFFFB596),
    background = Color(0xFF111716),
    surface = Color(0xFF19211F),
)

@Composable
fun LocalShareTheme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = LightColors, content = content)
}
