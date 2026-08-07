// Defines custom exceptions for network errors.

/// Base class for all API-related exceptions.
class ApiException implements Exception {
  const ApiException(this.message, {this.statusCode});

  final String message;
  final int? statusCode;

  @override
  String toString() => 'ApiException($statusCode): $message';
}

/// Thrown when the device cannot reach the backend (no connectivity, DNS fail).
class NetworkException extends ApiException {
  const NetworkException([String message = 'No internet connection. Please check your network.'])
      : super(message);
}

/// Thrown when a request exceeds its deadline.
class RequestTimeoutException extends ApiException {
  const RequestTimeoutException([String message = 'Request timed out. Please try again.'])
      : super(message);
}

/// Thrown when the server responds with a 4xx/5xx status.
class ServerException extends ApiException {
  const ServerException(super.message, {super.statusCode});
}
