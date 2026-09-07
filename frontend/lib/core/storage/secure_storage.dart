import 'package:flutter_secure_storage/flutter_secure_storage.dart';

class SecureStorage {
  SecureStorage._();

  static const _storage = FlutterSecureStorage();
  static const _tokenKey = 'jwt_token';
  static const _conversationIdKey = 'chat_conversation_id';

  static Future<void> saveToken(String token) async {
    await _storage.write(key: _tokenKey, value: token);
  }

  static Future<String?> getToken() async {
    return await _storage.read(key: _tokenKey);
  }

  static Future<void> deleteToken() async {
    await _storage.delete(key: _tokenKey);
  }

  // ── Chat conversation persistence ──────────────────────────────────────
  static Future<void> saveConversationId(String conversationId) async {
    await _storage.write(key: _conversationIdKey, value: conversationId);
  }

  static Future<String?> getConversationId() async {
    return await _storage.read(key: _conversationIdKey);
  }

  static Future<void> deleteConversationId() async {
    await _storage.delete(key: _conversationIdKey);
  }
}
