import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../api/support.dart';
import '../core/helplines.dart';
import '../core/providers.dart';
import '../core/theme.dart';
import 'glass.dart';

/// "Get help now" button shown on every student screen.
class HelpButton extends StatelessWidget {
  const HelpButton({super.key});

  @override
  Widget build(BuildContext context) {
    return FloatingActionButton.extended(
      heroTag: 'help',
      backgroundColor: AppTheme.sos,
      foregroundColor: Colors.white,
      icon: const Icon(Icons.support_agent),
      label: const Text('Get help now'),
      onPressed: () => showHelpSheet(context),
    );
  }
}

Future<void> showHelpSheet(BuildContext context) {
  return showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    builder: (context) => SafeArea(
      child: GlassSheet(
        child: ListView(
          shrinkWrap: true,
          padding: const EdgeInsets.fromLTRB(20, 0, 20, 20),
          children: [
            Text(
              "You're not alone. Talk to someone now:",
              style: Theme.of(context).textTheme.titleMedium,
            ),
            const SizedBox(height: 12),
            // Alerting a counsellor needs an account; signed out, the
            // helplines are the help.
            const _ContactIfSignedIn(),
            const HelplineTiles(),
          ],
        ),
      ),
    ),
  );
}

class _ContactIfSignedIn extends ConsumerWidget {
  const _ContactIfSignedIn();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    if (!ref.watch(signedInProvider)) return const SizedBox.shrink();
    return const Padding(
      padding: EdgeInsets.only(bottom: 8),
      child: ContactCounsellorButton(),
    );
  }
}

/// SOS: asks for confirmation, then alerts the college counsellor team.
class ContactCounsellorButton extends ConsumerStatefulWidget {
  const ContactCounsellorButton({super.key});

  @override
  ConsumerState<ContactCounsellorButton> createState() => _ContactState();
}

class _ContactState extends ConsumerState<ContactCounsellorButton> {
  bool _busy = false;

  Future<void> _send() async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Contact your counsellor?'),
        content: const Text(
          'Your college counsellor team will be alerted that you asked for '
          'help, and will reach out to you. Nothing you wrote is shared.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            key: const ValueKey('sos-confirm'),
            onPressed: () => Navigator.of(context).pop(true),
            child: const Text('Yes, alert them'),
          ),
        ],
      ),
    );
    if (ok != true || !mounted) return;
    setState(() => _busy = true);
    final messenger = ScaffoldMessenger.of(context);
    final navigator = Navigator.of(context);
    try {
      final support = await ref.read(sosApiProvider).send();
      if (!mounted) return;
      final parent = navigator.context;
      navigator.pop(); // close the help sheet, then confirm
      if (parent.mounted) await showSupportSheet(parent, support);
    } on Exception catch (_) {
      if (!mounted) return;
      setState(() => _busy = false);
      messenger.showSnackBar(
        const SnackBar(
          content: Text(
            'Could not reach your counsellor. Please call a helpline below.',
          ),
        ),
      );
    }
  }

  @override
  Widget build(BuildContext context) => FilledButton.icon(
    key: const ValueKey('sos-contact'),
    style: FilledButton.styleFrom(
      backgroundColor: AppTheme.sos,
      foregroundColor: Colors.white,
      minimumSize: const Size.fromHeight(48),
    ),
    onPressed: _busy ? null : _send,
    icon: _busy
        ? const SizedBox.square(
            dimension: 18,
            child: CircularProgressIndicator(strokeWidth: 2),
          )
        : const Icon(Icons.campaign),
    label: const Text('Contact my college counsellor'),
  );
}

/// Helplines with tap-to-call.
class HelplineTiles extends ConsumerWidget {
  const HelplineTiles({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) => Column(
    children: [
      for (final h in helplines)
        ListTile(
          key: ValueKey('call-${h.phone}'),
          contentPadding: EdgeInsets.zero,
          leading: const Icon(Icons.phone),
          title: Text('${h.name}: ${h.phone}'),
          subtitle: Text(h.note),
          trailing: const Icon(Icons.call),
          onTap: () async {
            try {
              await ref.read(linkOpenerProvider)(
                Uri(scheme: 'tel', path: h.phone),
              );
            } catch (_) {
              // No dialer (e.g. desktop web): the number is visible to copy.
            }
          },
        ),
    ],
  );
}

/// Shows a support message from the API. "urgent" = crisis card with
/// helplines (S-03); "suggest" = a gentle nudge.
Future<void> showSupportSheet(BuildContext context, Support support) {
  return showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    isDismissible: !support.isUrgent,
    builder: (context) {
      final text = Theme.of(context).textTheme;
      return SafeArea(
        child: GlassSheet(
          child: ListView(
            key: const ValueKey('support-sheet'),
            shrinkWrap: true,
            padding: const EdgeInsets.fromLTRB(20, 0, 20, 20),
            children: [
              Text(support.title, style: text.headlineSmall),
              const SizedBox(height: 8),
              Text(support.message, style: text.bodyLarge),
              const SizedBox(height: 16),
              const HelplineTiles(),
              const SizedBox(height: 8),
              FilledButton.tonal(
                key: const ValueKey('support-close'),
                onPressed: () => Navigator.of(context).pop(),
                child: Text(support.isUrgent ? 'I have seen this' : 'Close'),
              ),
            ],
          ),
        ),
      );
    },
  );
}

/// The "not a replacement for professional help" notice.
class DisclaimerBar extends StatelessWidget {
  const DisclaimerBar({super.key});

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Container(
      width: double.infinity,
      margin: const EdgeInsets.fromLTRB(12, 4, 12, 0),
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(14),
        gradient: Glass.fill(context, strength: 0.8),
        border: Border.all(color: Glass.rim(context)),
      ),
      child: Text(
        'This app supports your wellbeing. It does not replace professional help.',
        style: TextStyle(color: scheme.onSurfaceVariant, fontSize: 13),
      ),
    );
  }
}
