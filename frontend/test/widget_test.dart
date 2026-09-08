import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/core/widgets/dashed_border_painter.dart';
import 'package:frontend/features/advisor_chat/models/chat_message.dart';
import 'package:frontend/features/advisor_chat/widgets/chat_bubble.dart';

void main() {
  testWidgets('DashedBorderContainer renders child properly', (WidgetTester tester) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: Scaffold(
          body: DashedBorderContainer(
            child: Text('Drop PDF or CSV'),
          ),
        ),
      ),
    );

    expect(find.text('Drop PDF or CSV'), findsOneWidget);
  });

  testWidgets('ChatBubble renders user message with dark ink styling', (WidgetTester tester) async {
    final userMsg = ChatMessage(
      role: 'user',
      content: 'How can I increase my monthly savings?',
      timestamp: DateTime.now(),
    );

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: ChatBubble(message: userMsg),
        ),
      ),
    );

    expect(find.text('How can I increase my monthly savings?'), findsOneWidget);
  });

  testWidgets('ChatBubble renders assistant message and actionable takeaway embed', (WidgetTester tester) async {
    final assistantMsg = ChatMessage(
      role: 'assistant',
      content: 'Based on your statement:\nRecommendation: Cap weekly dining out at ₹2,000 to save ₹8,000.',
      timestamp: DateTime.now(),
    );

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: ChatBubble(message: assistantMsg),
        ),
      ),
    );

    expect(find.textContaining('Cap weekly dining out at ₹2,000 to save ₹8,000.'), findsWidgets);
    expect(find.text('RECOMMENDATION'), findsOneWidget);
  });
}

