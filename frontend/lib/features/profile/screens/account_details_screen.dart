import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exceptions.dart';
import '../../../core/widgets/section_frame.dart';
import '../../auth/providers/auth_provider.dart';
import '../../dashboard/widgets/dashboard_panel.dart';

class AccountDetailsScreen extends ConsumerStatefulWidget {
  const AccountDetailsScreen({super.key, required this.user});

  final Map<String, dynamic> user;

  @override
  ConsumerState<AccountDetailsScreen> createState() => _AccountDetailsState();
}

class _AccountDetailsState extends ConsumerState<AccountDetailsScreen> {
  final _form = GlobalKey<FormState>();
  late final _name =
      TextEditingController(text: widget.user['name'] as String?);
  late final _email =
      TextEditingController(text: widget.user['email'] as String?);
  final _password = TextEditingController();
  bool _busy = false;
  String? _error;

  bool get _emailChanged =>
      _email.text.trim().toLowerCase() != widget.user['email'];

  @override
  void dispose() {
    _name.dispose();
    _email.dispose();
    _password.dispose();
    super.dispose();
  }

  Future<void> _submit({bool remove = false}) async {
    if (_busy || (!remove && !_form.currentState!.validate())) return;
    if (remove && _password.text.isEmpty) {
      setState(
          () => _error = 'Enter your current password to remove the account.');
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final auth = ref.read(authProvider.notifier);
      if (remove) {
        await auth.deleteAccount(_password.text);
      } else {
        await auth.updateProfile(
          name: _name.text.trim(),
          email: _email.text.trim().toLowerCase(),
          currentPassword: _emailChanged ? _password.text : '',
        );
      }
      if (mounted) Navigator.of(context).pop();
    } catch (error) {
      if (mounted) {
        setState(() => _error = error is ApiException
            ? error.message
            : 'Could not update your account. Please try again.');
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _confirmRemoval() async {
    if (_password.text.isEmpty) {
      await _submit(remove: true);
      return;
    }
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Remove your account?'),
        content: const Text(
          'This permanently removes your sign-in and profile. Saved financial records are retained, and you will lose access to them.',
        ),
        actions: [
          TextButton(
              onPressed: () => Navigator.pop(context),
              child: const Text('Cancel')),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Remove account'),
          ),
        ],
      ),
    );
    if (mounted && confirmed == true) await _submit(remove: true);
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return SectionFrame(
      title: 'Account details',
      showBack: true,
      child: ListView(
        padding: const EdgeInsets.fromLTRB(24, 12, 24, 96),
        children: [
          DashboardPanel(
            padding: const EdgeInsets.all(24),
            child: Form(
              key: _form,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text('Personal information',
                      style: theme.textTheme.titleLarge),
                  const SizedBox(height: 20),
                  TextFormField(
                    controller: _name,
                    enabled: !_busy,
                    maxLength: 120,
                    decoration: const InputDecoration(
                        labelText: 'Full name', counterText: ''),
                    validator: (value) =>
                        value!.trim().isEmpty ? 'Enter your name' : null,
                  ),
                  const SizedBox(height: 16),
                  TextFormField(
                    controller: _email,
                    enabled: !_busy,
                    maxLength: 254,
                    keyboardType: TextInputType.emailAddress,
                    decoration: const InputDecoration(
                        labelText: 'Email address', counterText: ''),
                    validator: (value) => RegExp(r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
                            .hasMatch(value!.trim())
                        ? null
                        : 'Enter a valid email',
                  ),
                  const SizedBox(height: 16),
                  TextFormField(
                    controller: _password,
                    enabled: !_busy,
                    obscureText: true,
                    decoration:
                        const InputDecoration(labelText: 'Current password'),
                    validator: (value) => _emailChanged && value!.isEmpty
                        ? 'Enter your password to change email'
                        : null,
                  ),
                  const SizedBox(height: 8),
                  Text('Required to change your email or remove your account.',
                      style: theme.textTheme.bodySmall),
                  if (_error != null) ...[
                    const SizedBox(height: 12),
                    Semantics(
                        liveRegion: true,
                        child: Text(_error!,
                            style: TextStyle(color: theme.colorScheme.error))),
                  ],
                  const SizedBox(height: 20),
                  FilledButton(
                    onPressed: _busy ? null : () => _submit(),
                    child: Text(_busy ? 'Working…' : 'Save details'),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 24),
          Align(
            alignment: Alignment.centerLeft,
            child: TextButton.icon(
              onPressed: _busy ? null : _confirmRemoval,
              style: TextButton.styleFrom(
                  foregroundColor: theme.colorScheme.error),
              icon: const Icon(Icons.person_remove_outlined),
              label: const Text('Remove account'),
            ),
          ),
        ],
      ),
    );
  }
}
