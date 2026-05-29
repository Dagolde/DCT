package com.nodestech.dct

import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel
import android.os.Bundle
import android.app.NotificationChannel
import android.app.NotificationManager
import android.os.Build

class MainActivity : FlutterActivity() {

    private val CHANNEL = "com.nodestech.dct/platform"

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        createNotificationChannels()
    }

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)

        // Platform channel for native features
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, CHANNEL).setMethodCallHandler { call, result ->
            when (call.method) {
                "getDeviceInfo" -> {
                    result.success(mapOf(
                        "model" to android.os.Build.MODEL,
                        "manufacturer" to android.os.Build.MANUFACTURER,
                        "version" to android.os.Build.VERSION.RELEASE,
                    ))
                }
                else -> result.notImplemented()
            }
        }
    }

    private fun createNotificationChannels() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val manager = getSystemService(NotificationManager::class.java)

            // Main DCT notifications channel
            val dctChannel = NotificationChannel(
                "dct_notifications",
                "DCT Notifications",
                NotificationManager.IMPORTANCE_HIGH
            ).apply {
                description = "Submission accepted/rejected, issue report updates"
                enableVibration(true)
                enableLights(true)
            }

            // Sync service channel
            val syncChannel = NotificationChannel(
                "dct_sync",
                "DCT Sync",
                NotificationManager.IMPORTANCE_LOW
            ).apply {
                description = "Background data synchronization"
            }

            manager.createNotificationChannels(listOf(dctChannel, syncChannel))
        }
    }
}
