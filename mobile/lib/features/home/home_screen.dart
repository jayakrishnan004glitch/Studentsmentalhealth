import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/me_api.dart';
import '../../core/providers.dart';
import '../../shared/glass.dart';
import '../../shared/help_sheet.dart';
import '../../shared/mood.dart';
import '../journal/trend_bars.dart';

/// S-01 Home: greeting, quick mood check-in, this week's mood and streak.
/// Chat, questionnaires and resources come in later steps.
class HomeScreen extends ConsumerWidget {
  const HomeScreen({super.key, required this.me});
  final Me me;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final name = me.profile.displayName ?? 'there';
    final text = Theme.of(context).textTheme;
    return Scaffold(
      appBar: AppBar(
        title: const Text('MH Companion'),
        actions: [
          IconButton(
            tooltip: 'Sign out',
            icon: const Icon(Icons.logout),
            onPressed: () => ref.read(supabaseProvider).auth.signOut(),
          ),
        ],
      ),
      floatingActionButton: const HelpButton(),
      body: Column(
        children: [
          const DisclaimerBar(),
          Expanded(
            child: ListView(
              padding: const EdgeInsets.fromLTRB(16, 16, 16, 96),
              children: [
                // Front-most layer: the check-in floats closest to you.
                GlassPanel(
                  lift: 1.4,
                  strength: 1.1,
                  padding: const EdgeInsets.fromLTRB(20, 20, 20, 16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Hi $name',
                        style: text.headlineMedium?.copyWith(
                          fontWeight: FontWeight.w600,
                          letterSpacing: -0.5,
                        ),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        'How are you feeling today?',
                        style: text.titleMedium,
                      ),
                      const SizedBox(height: 14),
                      MoodPicker(
                        onSelected: (score) =>
                            context.push('/journal/new?mood=$score'),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 18),
                const _WeekCard(),
                const _MessagesCard(),
                Card(
                  child: ListTile(
                    key: const ValueKey('open-academics'),
                    leading: const Icon(Icons.fact_check_outlined),
                    title: const Text('My academics'),
                    subtitle: const Text(
                      'Attendance, marks, exam timetable and notices',
                    ),
                    trailing: const Icon(Icons.chevron_right),
                    onTap: () => context.push('/academics'),
                  ),
                ),
                Card(
                  child: ListTile(
                    key: const ValueKey('open-study'),
                    leading: const Icon(Icons.school_outlined),
                    title: const Text('KTU study material'),
                    subtitle: Text(
                      me.profile.hasStudyProfile
                          ? 'S${me.profile.semester} · ${me.profile.branch} · '
                                '${me.profile.ktuScheme} scheme'
                          : 'Set up your course to see your subjects',
                    ),
                    trailing: const Icon(Icons.chevron_right),
                    onTap: () => context.push('/study'),
                  ),
                ),
                Card(
                  child: ListTile(
                    key: const ValueKey('open-chat'),
                    leading: const Icon(Icons.chat_bubble_outline),
                    title: const Text('Talk to your companion'),
                    subtitle: const Text(
                      'College rules, library, exams, or how you feel',
                    ),
                    trailing: const Icon(Icons.chevron_right),
                    onTap: () => context.push('/chat'),
                  ),
                ),
                Card(
                  child: ListTile(
                    key: const ValueKey('open-questionnaires'),
                    leading: const Icon(Icons.assignment_outlined),
                    title: const Text('Check-in questionnaires'),
                    subtitle: const Text('PHQ-9, GAD-7, DASS-21 · 2–5 min'),
                    trailing: const Icon(Icons.chevron_right),
                    onTap: () => context.push('/questionnaires'),
                  ),
                ),
                const _ComingSoon(Icons.menu_book_outlined, 'Resources'),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// Streak + this week's mood bars; opens the journal.
class _WeekCard extends ConsumerWidget {
  const _WeekCard();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final insights = ref.watch(journalInsightsProvider(7));
    final text = Theme.of(context).textTheme;
    return Card(
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        key: const ValueKey('open-journal'),
        onTap: () => context.push('/journal'),
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: insights.when(
            loading: () => const SizedBox(
              height: 72,
              child: Center(child: CircularProgressIndicator()),
            ),
            error: (_, _) => const ListTile(
              contentPadding: EdgeInsets.zero,
              leading: Icon(Icons.insights),
              title: Text('Journal'),
              subtitle: Text('Could not load this week. Tap to open.'),
            ),
            data: (i) => Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    const Icon(Icons.local_fire_department_outlined),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        i.streakDays == 0
                            ? 'Start a check-in streak today'
                            : '${i.streakDays}-day check-in streak',
                        style: text.titleSmall,
                      ),
                    ),
                    const Icon(Icons.chevron_right),
                  ],
                ),
                const SizedBox(height: 12),
                if (i.entries == 0)
                  Text(
                    'Your mood this week will appear here.',
                    style: text.bodySmall,
                  )
                else ...[
                  TrendBars(
                    days: i.days,
                    value: (d) => d.moodAvg,
                    max: 5,
                    height: 48,
                    semanticsUnit: 'mood out of 5',
                  ),
                  const SizedBox(height: 4),
                  Text('Mood this week', style: text.bodySmall),
                ],
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _ComingSoon extends StatelessWidget {
  const _ComingSoon(this.icon, this.label);
  final IconData icon;
  final String label;

  @override
  Widget build(BuildContext context) => Card(
    child: ListTile(
      leading: Icon(icon),
      title: Text(label),
      subtitle: const Text('Coming in the next steps'),
      enabled: false,
    ),
  );
}

/// Opens the coordinator chat; shows how many replies are unread.
class _MessagesCard extends ConsumerWidget {
  const _MessagesCard();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final unread = ref.watch(unreadMessagesProvider).value ?? 0;
    return Card(
      child: ListTile(
        key: const ValueKey('open-messages'),
        leading: Badge(
          isLabelVisible: unread > 0,
          label: Text('$unread'),
          child: const Icon(Icons.forum_outlined),
        ),
        title: const Text('Message your coordinator'),
        subtitle: Text(
          unread > 0
              ? '$unread new ${unread == 1 ? 'reply' : 'replies'}'
              : 'Attendance, exams, leave or anything else',
        ),
        trailing: const Icon(Icons.chevron_right),
        onTap: () async {
          await context.push('/messages');
          ref.invalidate(unreadMessagesProvider);
        },
      ),
    );
  }
}
