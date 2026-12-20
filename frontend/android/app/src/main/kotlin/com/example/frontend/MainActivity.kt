package com.example.frontend

import android.Manifest
import android.content.pm.PackageManager
import android.os.Build
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    private var pendingPermission: Pair<Int, MethodChannel.Result>? = null

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "financial_advisor/sip_reminder")
            .setMethodCallHandler { call, result ->
                if (call.method != "update") {
                    result.notImplemented()
                    return@setMethodCallHandler
                }
                val day = call.argument<Int>("day")
                pendingPermission?.second?.success(false)
                pendingPermission = null
                when {
                    day == null -> {
                        SipReminderReceiver.cancel(this)
                        result.success(true)
                    }
                    day !in 1..28 -> result.error("invalid_day", "Use day 1 through 28.", null)
                    Build.VERSION.SDK_INT >= 33 &&
                        checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) !=
                        PackageManager.PERMISSION_GRANTED -> {
                        pendingPermission = day to result
                        requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 8401)
                    }
                    else -> result.success(SipReminderReceiver.configure(this, day))
                }
            }
    }

    override fun onRequestPermissionsResult(
        requestCode: Int, permissions: Array<out String>, grantResults: IntArray
    ) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode != 8401) return
        val (day, result) = pendingPermission ?: return
        pendingPermission = null
        result.success(
            grantResults.firstOrNull() == PackageManager.PERMISSION_GRANTED &&
                SipReminderReceiver.configure(this, day)
        )
    }
}
