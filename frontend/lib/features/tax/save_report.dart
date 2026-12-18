import 'dart:io';
import 'dart:typed_data';
import 'package:file_picker/file_picker.dart';

Future<bool> saveReport(Uint8List data, String name) async {
  if (Platform.isAndroid || Platform.isIOS) {
    final directory = await FilePicker.platform.getDirectoryPath();
    if (directory == null) return false;
    final file =
        File('$directory/${DateTime.now().millisecondsSinceEpoch}-$name');
    await file.writeAsBytes(data, flush: true);
    return true;
  }
  final path = await FilePicker.platform.saveFile(
      fileName: name,
      type: FileType.custom,
      allowedExtensions: [name.split('.').last]);
  if (path == null) return false;
  await File(path).writeAsBytes(data, flush: true);
  return true;
}
