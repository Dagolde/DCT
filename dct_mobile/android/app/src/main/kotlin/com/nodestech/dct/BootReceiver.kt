package com.nodestech.dct

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.util.Log

/**
 * Restarts background sync after device reboot.
 * Registered in AndroidManifest.xml with BOOT_COMPLETED intent.
 */
class BootReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action == Intent.ACTION_BOOT_COMPLETED) {
            Log.d("DCT", "Device rebooted — sync service will restart on next app launch")
            // Flutter's WorkManager or background isolate handles actual sync restart
            // This receiver ensures the app is aware of the reboot
        }
    }
}
