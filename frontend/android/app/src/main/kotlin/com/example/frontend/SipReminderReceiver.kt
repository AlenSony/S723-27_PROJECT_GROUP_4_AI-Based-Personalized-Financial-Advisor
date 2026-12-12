package com.example.frontend

import android.app.AlarmManager
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.os.Build
import java.util.Calendar

class SipReminderReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val day = preferences(context).getInt("day", 0)
        if (day !in 1..28) return
        if (intent.action == REMINDER_ACTION && intent.getIntExtra("day", 0) == day) {
            show(context)
        }
        schedule(context, day)
    }

    private fun show(context: Context) {
        val manager = context.getSystemService(NotificationManager::class.java)
        if (!manager.areNotificationsEnabled()) return
        val openApp = PendingIntent.getActivity(
            context, ID, Intent(context, MainActivity::class.java),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )
        val notification = builder(context)
            .setSmallIcon(android.R.drawable.ic_dialog_info)
            .setContentTitle("Monthly SIP reminder")
            .setContentText("Review your saved goal and mutual fund contribution in Investments.")
            .setContentIntent(openApp)
            .setAutoCancel(true)
            .build()
        manager.notify(ID, notification)
    }

    companion object {
        private const val ID = 8402
        private const val CHANNEL = "sip_reminders"
        private const val REMINDER_ACTION = "com.example.frontend.SIP_REMINDER"

        private fun preferences(context: Context) =
            context.getSharedPreferences(CHANNEL, Context.MODE_PRIVATE)

        fun configure(context: Context, day: Int): Boolean {
            val manager = context.getSystemService(NotificationManager::class.java)
            if (!manager.areNotificationsEnabled()) return false
            if (Build.VERSION.SDK_INT >= 26) {
                manager.createNotificationChannel(
                    NotificationChannel(CHANNEL, "SIP reminders", NotificationManager.IMPORTANCE_DEFAULT)
                )
                if (manager.getNotificationChannel(CHANNEL).importance ==
                    NotificationManager.IMPORTANCE_NONE) return false
            }
            preferences(context).edit().putInt("day", day).apply()
            schedule(context, day)
            return true
        }

        fun cancel(context: Context) {
            preferences(context).edit().remove("day").apply()
            context.getSystemService(AlarmManager::class.java).cancel(alarmIntent(context, 0))
            context.getSystemService(NotificationManager::class.java).cancel(ID)
        }

        private fun alarmIntent(context: Context, day: Int) = PendingIntent.getBroadcast(
            context, ID, Intent(context, SipReminderReceiver::class.java)
                .setAction(REMINDER_ACTION).putExtra("day", day),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )

        private fun schedule(context: Context, day: Int) {
            val now = Calendar.getInstance()
            val next = (now.clone() as Calendar).apply {
                set(Calendar.DAY_OF_MONTH, day)
                set(Calendar.HOUR_OF_DAY, 9)
                set(Calendar.MINUTE, 0)
                set(Calendar.SECOND, 0)
                set(Calendar.MILLISECOND, 0)
                if (!after(now)) add(Calendar.MONTH, 1)
            }
            context.getSystemService(AlarmManager::class.java).setAndAllowWhileIdle(
                AlarmManager.RTC_WAKEUP, next.timeInMillis, alarmIntent(context, day)
            )
        }

        @Suppress("DEPRECATION")
        private fun builder(context: Context) = if (Build.VERSION.SDK_INT >= 26) {
            Notification.Builder(context, CHANNEL)
        } else {
            Notification.Builder(context)
        }
    }
}
