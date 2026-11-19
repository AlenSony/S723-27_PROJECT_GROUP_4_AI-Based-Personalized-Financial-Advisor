import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../features/auth/providers/auth_provider.dart';

class AppNavigationShell extends ConsumerWidget {
  const AppNavigationShell({
    super.key,
    required this.navigationShell,
  });

  final StatefulNavigationShell navigationShell;

  void _onGoBranch(int index) {
    navigationShell.goBranch(
      index,
      initialLocation: index == navigationShell.currentIndex,
    );
  }

  void _handleSignOut(BuildContext context, WidgetRef ref) async {
    await ref.read(authProvider.notifier).logout();
    // The router's redirect will automatically kick them to login
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final width = MediaQuery.of(context).size.width;
    final isWide = width >= 700;

    // Chat FAB
    final Widget chatFab = FloatingActionButton(
      onPressed: () => context.push('/chat'),
      child: const Icon(Icons.chat_bubble_outline),
    );

    if (isWide) {
      return Scaffold(
        body: SafeArea(
            child: Column(children: [
          Padding(
              padding: const EdgeInsets.fromLTRB(24, 16, 24, 12),
              child: Row(children: [
                Icon(Icons.account_balance_wallet_outlined,
                    color: Theme.of(context).colorScheme.primary, size: 28),
                const SizedBox(width: 24),
                Expanded(
                    child: Align(
                        alignment: Alignment.center,
                        child: Container(
                          padding: const EdgeInsets.all(6),
                          decoration: BoxDecoration(
                              color: Theme.of(context).colorScheme.surface,
                              borderRadius: BorderRadius.circular(32)),
                          child: Wrap(spacing: 4, children: [
                            for (var index = 0; index < 4; index++)
                              TextButton(
                                  onPressed: () => _onGoBranch(index),
                                  style: TextButton.styleFrom(
                                    backgroundColor:
                                        navigationShell.currentIndex == index
                                            ? Theme.of(context)
                                                .colorScheme
                                                .primary
                                                .withValues(alpha: 0.10)
                                            : null,
                                    foregroundColor:
                                        navigationShell.currentIndex == index
                                            ? Theme.of(context)
                                                .colorScheme
                                                .primary
                                            : Theme.of(context)
                                                .colorScheme
                                                .onSurfaceVariant,
                                    padding: const EdgeInsets.symmetric(
                                        horizontal: 20, vertical: 18),
                                  ),
                                  child: Text(const [
                                    'Dashboard',
                                    'Investments',
                                    'Loans',
                                    'Profile'
                                  ][index])),
                          ]),
                        ))),
                IconButton(
                    icon: const Icon(Icons.logout_rounded),
                    onPressed: () => _handleSignOut(context, ref),
                    tooltip: 'Sign Out'),
              ])),
          Expanded(child: navigationShell),
        ])),
        floatingActionButton: chatFab,
      );
    }

    return Scaffold(
      body: navigationShell,
      bottomNavigationBar: BottomNavigationBar(
        currentIndex: navigationShell.currentIndex,
        onTap: _onGoBranch,
        type: BottomNavigationBarType.fixed,
        items: const [
          BottomNavigationBarItem(
            icon: Icon(Icons.dashboard_outlined),
            activeIcon: Icon(Icons.dashboard),
            label: 'Dashboard',
          ),
          BottomNavigationBarItem(
            icon: Icon(Icons.trending_up_outlined),
            activeIcon: Icon(Icons.trending_up),
            label: 'Investments',
          ),
          BottomNavigationBarItem(
            icon: Icon(Icons.account_balance_outlined),
            activeIcon: Icon(Icons.account_balance),
            label: 'Loans',
          ),
          BottomNavigationBarItem(
            icon: Icon(Icons.person_outline),
            activeIcon: Icon(Icons.person),
            label: 'Profile',
          ),
        ],
      ),
      floatingActionButton: chatFab,
    );
  }
}
