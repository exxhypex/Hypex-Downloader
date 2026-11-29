package com.exxhypex.hypexdownloader.core.logging

import android.util.Log
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** Small persistent diagnostic log shared with the embedded Python engine. */
object AppLog {
    @Volatile private var logFile: File? = null
    private val lock = Any()
    private const val MAX_BYTES = 1_500_000L

    fun initialize(filesDir: File) {
        synchronized(lock) {
            val directory = File(filesDir, "logs").apply { mkdirs() }
            logFile = File(directory, "hypex.log")
            write("INFO", "AppLog", "Diagnostic logging initialized")
        }
    }

    fun info(tag: String, message: String) = write("INFO", tag, message)
    fun warn(tag: String, message: String) = write("WARN", tag, message)
    fun error(tag: String, message: String, error: Throwable? = null) =
        write("ERROR", tag, message + (error?.let { "\n" + Log.getStackTraceString(it) } ?: ""))

    fun read(): String = synchronized(lock) {
        runCatching { logFile?.takeIf { it.exists() }?.readText().orEmpty() }
            .getOrDefault("Unable to read diagnostic log")
    }

    fun clear() = synchronized(lock) {
        runCatching { logFile?.writeText("") }
        write("INFO", "AppLog", "Log cleared")
    }

    private fun write(level: String, tag: String, message: String) {
        val line = synchronized(lock) {
            val time = SimpleDateFormat("yyyy-MM-dd HH:mm:ss.SSS", Locale.US).format(Date())
            "[$time][$level][$tag] $message"
        }
        when (level) {
            "ERROR" -> Log.e(tag, message)
            "WARN" -> Log.w(tag, message)
            else -> Log.i(tag, message)
        }
        synchronized(lock) {
            runCatching {
                val file = logFile ?: return
                if (file.exists() && file.length() > MAX_BYTES) {
                    val tail = file.readLines().takeLast(5000).joinToString("\n")
                    file.writeText(tail + "\n")
                }
                file.appendText(line + "\n")
            }
        }
    }
}
