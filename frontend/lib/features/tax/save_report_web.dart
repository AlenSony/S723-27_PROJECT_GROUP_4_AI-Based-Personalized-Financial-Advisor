import 'dart:js_interop';
import 'dart:typed_data';
import 'package:web/web.dart';

Future<bool> saveReport(Uint8List data, String name) async {
  final url = URL.createObjectURL(Blob([data.toJS].toJS));
  try {
    HTMLAnchorElement()
      ..href = url
      ..download = name
      ..click();
    await Future<void>.delayed(const Duration(seconds: 1));
    return true;
  } finally {
    URL.revokeObjectURL(url);
  }
}
