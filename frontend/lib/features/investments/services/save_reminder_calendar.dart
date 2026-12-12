import 'dart:io';

import 'package:file_picker/file_picker.dart';

Future<bool> saveReminderCalendar(String calendar) async {
  final path = await FilePicker.platform.saveFile(
    fileName: 'monthly-sip-reminder.ics',
    type: FileType.custom,
    allowedExtensions: ['ics'],
  );
  if (path == null) return false;
  await File(path).writeAsString(calendar);
  return true;
}
