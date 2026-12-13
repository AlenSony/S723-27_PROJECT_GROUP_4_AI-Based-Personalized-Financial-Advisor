import 'dart:convert';

import 'package:web/web.dart';

Future<bool> saveReminderCalendar(String calendar) async {
  final uri =
      Uri.dataFromString(calendar, mimeType: 'text/calendar', encoding: utf8);
  HTMLAnchorElement()
    ..href = uri.toString()
    ..download = 'monthly-sip-reminder.ics'
    ..click();
  return true;
}
