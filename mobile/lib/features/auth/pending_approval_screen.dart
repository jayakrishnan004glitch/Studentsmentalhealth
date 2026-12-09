import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/providers.dart';
import '../../shared/glass.dart';
import '../../shared/help_sheet.dart';

/// Shown after sign-up until a college coordinator approves the account.
/// Checks again every 10 seconds, so approval moves the student on by itself.
class PendingApprovalScreen extends ConsumerStatefulWidget {
  const PendingApprovalScreen({super.key, this.rejected = false});
  final bool rejected;

  @override
  ConsumerState<PendingApprovalScreen> createState() => _PendingState();
}

class _PendingState extends ConsumerState<PendingApprovalScreen> {
  Timer? _poll;

  @override
  void initState() {
    super.initState();
    if (!widget.rejected) {
      _poll = Timer.periodic(
        const Duration(seconds: 10),
        (_) => ref.invalidate(meProvider),
      );
    }
  }

  @override
  void dispose() {
    _poll?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final me = ref.watch(meProvider).value;
    final name = me?.profile.displayName;
    return Scaffold(
      floatingActionButton: const HelpButton(),
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: GlassPanel(
                lift: 1.5,
                radius: 32,
                padding: const EdgeInsets.fromLTRB(24, 28, 24, 20),
                child: Column(
                  key: const ValueKey('pending-approval'),
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Icon(
                      widget.rejected
                          ? Icons.block
                          : Icons.hourglass_top_rounded,
                      size: 44,
                      color: Theme.of(context).colorScheme.primary,
                    ),
                    const SizedBox(height: 12),
                    Text(
                      widget.rejected
                          ? 'Request not approved'
                          : 'Request pending',
                      style: text.headlineSmall,
                      textAlign: TextAlign.center,
                    ),
                    const SizedBox(height: 8),
                    Text(
                      widget.rejected
                          ? 'Your college coordinator did not approve this '
                                'account. Please contact them if you think this '
                                'is a mistake.'
                          : '${name == null ? 'Thanks' : 'Thanks, $name'}! '
                                'Your account is waiting for approval from your '
                                'college coordinator. This page updates by '
                                'itself once they accept it.',
                      style: text.bodyMedium,
                      textAlign: TextAlign.center,
                    ),
                    if (!widget.rejected) ...[
                      const SizedBox(height: 20),
                      const LinearProgressIndicator(),
                    ],
                    const SizedBox(height: 20),
                    if (!widget.rejected)
                      OutlinedButton(
                        key: const ValueKey('pending-refresh'),
                        onPressed: () => ref.invalidate(meProvider),
                        child: const Text('Check again'),
                      ),
                    TextButton(
                      onPressed: () =>
                          ref.read(supabaseProvider).auth.signOut(),
                      child: const Text('Sign out'),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      'Need help right now? Tap "Get help now" any time.',
                      style: text.bodySmall,
                      textAlign: TextAlign.center,
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
