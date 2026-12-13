import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:intl/intl.dart';

import 'save_reminder_calendar.dart'
    if (dart.library.js_interop) 'save_reminder_calendar_web.dart';

const _channel = MethodChannel('financial_advisor/sip_reminder');

bool get supportsSipNotifications =>
    !kIsWeb &&
    (defaultTargetPlatform == TargetPlatform.android ||
        defaultTargetPlatform == TargetPlatform.iOS);

Future<bool> updateSipReminder(int? day) async {
  if (!supportsSipNotifications) return false;
  try {
    return await _channel.invokeMethod<bool>('update', {'day': day}) ?? false;
  } on PlatformException {
    return false;
  } on MissingPluginException {
    return false;
  }
}

Future<bool> exportSipReminder(int day) async {
  final now = DateTime.now();
  var first = DateTime(now.year, now.month, day, 9);
  if (!first.isAfter(now)) first = DateTime(now.year, now.month + 1, day, 9);
  final format = DateFormat("yyyyMMdd'T'HHmmss", 'en');
  return saveReminderCalendar([
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    'PRODID:-//Financial Advisor//Monthly SIP Reminder//EN',
    'BEGIN:VEVENT',
    'UID:monthly-sip-reminder@financial-advisor',
    'DTSTAMP:${format.format(now.toUtc())}Z',
    'DTSTART:${format.format(first)}',
    'RRULE:FREQ=MONTHLY;BYMONTHDAY=$day',
    'SUMMARY:Monthly SIP reminder',
    'DESCRIPTION:Review your mutual fund contribution in Investments.',
    'BEGIN:VALARM',
    'ACTION:DISPLAY',
    'DESCRIPTION:Monthly SIP reminder',
    'TRIGGER:PT0S',
    'END:VALARM',
    'END:VEVENT',
    'END:VCALENDAR',
    '',
  ].join('\r\n'));
}
