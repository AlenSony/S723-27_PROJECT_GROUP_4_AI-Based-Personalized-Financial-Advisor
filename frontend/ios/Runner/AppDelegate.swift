import Flutter
import UIKit
import UserNotifications

@main
@objc class AppDelegate: FlutterAppDelegate, FlutterImplicitEngineDelegate {
  private let sipReminderID = "monthly-sip-reminder"
  private var reminderUpdate = UUID()

  override func application(
    _ application: UIApplication,
    didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]?
  ) -> Bool {
    UNUserNotificationCenter.current().delegate = self
    return super.application(application, didFinishLaunchingWithOptions: launchOptions)
  }

  func didInitializeImplicitFlutterEngine(_ engineBridge: FlutterImplicitEngineBridge) {
    GeneratedPluginRegistrant.register(with: engineBridge.pluginRegistry)
    let channel = FlutterMethodChannel(
      name: "financial_advisor/sip_reminder",
      binaryMessenger: engineBridge.applicationRegistrar.messenger()
    )
    channel.setMethodCallHandler { [weak self] call, result in
      guard call.method == "update", let self = self else {
        result(FlutterMethodNotImplemented)
        return
      }
      let day = (call.arguments as? [String: Any])?["day"] as? Int
      self.updateSipReminder(day, result: result)
    }
  }

  private func updateSipReminder(_ day: Int?, result: @escaping FlutterResult) {
    reminderUpdate = UUID()
    let update = reminderUpdate
    let center = UNUserNotificationCenter.current()
    guard let day = day else {
      center.removePendingNotificationRequests(withIdentifiers: [sipReminderID])
      center.removeDeliveredNotifications(withIdentifiers: [sipReminderID])
      result(true)
      return
    }
    guard (1...28).contains(day) else {
      result(FlutterError(code: "invalid_day", message: "Use day 1 through 28.", details: nil))
      return
    }
    center.requestAuthorization(options: [.alert, .sound]) { granted, _ in
      DispatchQueue.main.async {
        guard granted, update == self.reminderUpdate else {
          result(false)
          return
        }
        let content = UNMutableNotificationContent()
        content.title = "Monthly SIP reminder"
        content.body = "Review your saved goal and mutual fund contribution in Investments."
        content.sound = .default
        let trigger = UNCalendarNotificationTrigger(
          dateMatching: DateComponents(hour: 9, minute: 0, day: day), repeats: true
        )
        center.add(UNNotificationRequest(
          identifier: self.sipReminderID, content: content, trigger: trigger
        )) { error in
          DispatchQueue.main.async { result(error == nil) }
        }
      }
    }
  }

  override func userNotificationCenter(
    _ center: UNUserNotificationCenter,
    willPresent notification: UNNotification,
    withCompletionHandler completionHandler: @escaping (UNNotificationPresentationOptions) -> Void
  ) {
    if notification.request.identifier != sipReminderID {
      super.userNotificationCenter(center, willPresent: notification, withCompletionHandler: completionHandler)
    } else if #available(iOS 14.0, *) {
      completionHandler([.banner, .list, .sound])
    } else {
      completionHandler([.alert, .sound])
    }
  }
}
