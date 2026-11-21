import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/features/advisor_chat/models/chat_message.dart';
import 'package:frontend/features/advisor_chat/widgets/chat_bubble.dart';
import 'package:frontend/features/advisor_chat/widgets/chat_input_bar.dart';

void main() {
  testWidgets(
      'ChatBubble displays followUpQuestions and triggers onSuggestionTap',
      (WidgetTester tester) async {
    String? tappedPrompt;
    final assistantMsg = ChatMessage(
      role: 'assistant',
      content: 'Here is your monthly summary.',
      timestamp: DateTime.now(),
      followUpQuestions: [
        'How can I reduce dining expenses?',
        'Show my emergency fund status',
      ],
    );

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: ChatBubble(
            message: assistantMsg,
            onSuggestionTap: (prompt) {
              tappedPrompt = prompt;
            },
          ),
        ),
      ),
    );

    // Both follow-up questions should be rendered
    expect(find.text('How can I reduce dining expenses?'), findsOneWidget);
    expect(find.text('Show my emergency fund status'), findsOneWidget);

    // Tap on the first follow-up question
    await tester.tap(find.text('How can I reduce dining expenses?'));
    await tester.pumpAndSettle();

    expect(tappedPrompt, 'How can I reduce dining expenses?');
  });

  testWidgets('ChatInputBar allows typing, sends prompt, clears, and refocuses',
      (WidgetTester tester) async {
    String? sentMessage;

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: ChatInputBar(
            onSend: (msg) {
              sentMessage = msg;
            },
            isSending: false,
          ),
        ),
      ),
    );

    final inputFinder = find.byType(TextField);
    expect(inputFinder, findsOneWidget);

    // Type prompt 1
    await tester.enterText(inputFinder, 'What is my highest expense?');
    await tester.pumpAndSettle();

    // Tap send button (arrow icon appears when text is present)
    final sendFinder = find.byIcon(Icons.arrow_upward_rounded);
    expect(sendFinder, findsOneWidget);

    await tester.tap(sendFinder);
    await tester.pumpAndSettle();

    expect(sentMessage, 'What is my highest expense?');
    // Text field should now be cleared
    final textField = tester.widget<TextField>(inputFinder);
    expect(textField.controller?.text, '');
  });

  testWidgets('ChatInputBar keeps a draft while a reply is pending',
      (WidgetTester tester) async {
    final sentMessages = <String>[];

    Future<void> buildComposer({required bool isSending}) async {
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: ChatInputBar(
              onSend: sentMessages.add,
              isSending: isSending,
            ),
          ),
        ),
      );
    }

    await buildComposer(isSending: true);
    await tester.enterText(find.byType(TextField), 'Show my spending trend');
    await tester.testTextInput.receiveAction(TextInputAction.send);
    expect(sentMessages, isEmpty);

    await buildComposer(isSending: false);
    expect(find.text('Show my spending trend'), findsOneWidget);
    await tester.tap(find.byTooltip('Send message'));
    expect(sentMessages, ['Show my spending trend']);
  });
}
