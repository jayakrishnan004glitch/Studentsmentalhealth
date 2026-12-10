import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/academics_api.dart';
import '../../core/providers.dart';
import '../../shared/glass.dart';
import '../../shared/help_sheet.dart';

/// My academics: attendance, marks, exam timetable and notices from the
/// college coordinators.
class AcademicsScreen extends ConsumerWidget {
  const AcademicsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final data = ref.watch(academicsProvider);
    return DefaultTabController(
      length: 4,
      child: Scaffold(
        appBar: AppBar(
          title: const Text('My academics'),
          bottom: const TabBar(
            isScrollable: true,
            tabAlignment: TabAlignment.start,
            tabs: [
              Tab(text: 'Attendance'),
              Tab(text: 'Marks'),
              Tab(text: 'Timetable'),
              Tab(text: 'Notices'),
            ],
          ),
        ),
        floatingActionButton: const HelpButton(),
        floatingActionButtonLocation: FloatingActionButtonLocation.startFloat,
        body: data.when(
          loading: () => const Center(child: CircularProgressIndicator()),
          error: (_, _) => Center(
            child: TextButton(
              onPressed: () => ref.invalidate(academicsProvider),
              child: const Text('Could not load. Retry'),
            ),
          ),
          data: (a) => RefreshIndicator(
            onRefresh: () => ref.refresh(academicsProvider.future),
            child: TabBarView(
              children: [
                _Attendance(a),
                _Marks(a.marks),
                _Timetable(a.timetable),
                _Notices(a.notices),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

Widget _empty(BuildContext context, IconData icon, String text) => ListView(
  padding: const EdgeInsets.all(32),
  children: [
    const SizedBox(height: 40),
    Icon(icon, size: 40, color: Theme.of(context).colorScheme.outline),
    const SizedBox(height: 12),
    Text(text, textAlign: TextAlign.center),
  ],
);

class _Attendance extends StatelessWidget {
  const _Attendance(this.a);
  final StudentAcademics a;

  @override
  Widget build(BuildContext context) {
    if (a.department == null || a.year == null) {
      return _empty(
        context,
        Icons.school_outlined,
        'Your department and year are not set, so no classes are linked yet. '
        'Ask your coordinator to update your profile.',
      );
    }
    if (a.attendance.isEmpty) {
      return _empty(
        context,
        Icons.event_available_outlined,
        'No courses for ${a.department} · Year ${a.year} yet.',
      );
    }
    final text = Theme.of(context).textTheme;
    final scheme = Theme.of(context).colorScheme;
    final low = a.attendance.where((c) => c.low).toList();
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 96),
      children: [
        if (low.isNotEmpty)
          Padding(
            padding: const EdgeInsets.only(bottom: 12),
            child: GlassPanel(
              key: const ValueKey('attendance-warning'),
              padding: const EdgeInsets.all(16),
              child: Row(
                children: [
                  Icon(Icons.warning_amber_rounded, color: scheme.error),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Text(
                      'Attendance below 75% in ${low.map((c) => c.code).join(', ')}. '
                      'KTU needs 75% to sit the end-semester exam. If something '
                      'is making it hard to attend, your counsellor can help.',
                    ),
                  ),
                ],
              ),
            ),
          ),
        for (final c in a.attendance)
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Expanded(
                        child: Text(
                          '${c.code} · ${c.name}',
                          style: text.titleSmall,
                        ),
                      ),
                      Text(
                        c.pct == null ? '—' : '${c.pct!.toStringAsFixed(1)}%',
                        style: text.titleMedium?.copyWith(
                          color: c.low ? scheme.error : null,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 10),
                  LinearProgressIndicator(
                    value: c.pct == null ? 0 : c.pct! / 100,
                    color: c.low ? scheme.error : null,
                    minHeight: 8,
                  ),
                  const SizedBox(height: 6),
                  Text(
                    c.total == 0
                        ? 'No classes recorded yet'
                        : '${c.attended} of ${c.total} classes attended'
                              '${c.low ? ' · attend the next ${c.classesToRecover} to reach 75%' : ''}',
                    style: text.bodySmall,
                  ),
                ],
              ),
            ),
          ),
      ],
    );
  }
}

const _kindLabel = {
  'series_test': 'Series test',
  'internal': 'Internal',
  'assignment': 'Assignment',
  'lab': 'Lab exam',
  'end_semester': 'End semester',
  'other': 'Exam',
};

String _date(BuildContext context, DateTime d) =>
    MaterialLocalizations.of(context).formatMediumDate(d);

String _time(String? hhmmss) {
  if (hhmmss == null) return '';
  final parts = hhmmss.split(':').map(int.parse).toList();
  final h = parts[0];
  return '${h % 12 == 0 ? 12 : h % 12}:${parts[1].toString().padLeft(2, '0')} '
      '${h < 12 ? 'AM' : 'PM'}';
}

class _Marks extends StatelessWidget {
  const _Marks(this.marks);
  final List<StudentMark> marks;

  @override
  Widget build(BuildContext context) {
    if (marks.isEmpty) {
      return _empty(
        context,
        Icons.grading_outlined,
        'No results published yet. They appear here when your coordinator '
        'publishes them.',
      );
    }
    final text = Theme.of(context).textTheme;
    final scheme = Theme.of(context).colorScheme;
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 96),
      children: [
        for (final m in marks)
          Card(
            child: ListTile(
              contentPadding: const EdgeInsets.symmetric(
                horizontal: 16,
                vertical: 8,
              ),
              title: Text('${m.courseCode} · ${m.title}'),
              subtitle: Text(
                '${_kindLabel[m.kind] ?? 'Exam'} · ${_date(context, m.examDate)}'
                '${m.classAverage == null ? '' : ' · class average ${m.classAverage!.toStringAsFixed(1)}'}',
              ),
              trailing: m.absent
                  ? Text('Absent', style: TextStyle(color: scheme.error))
                  : Text(
                      '${m.marks!.toStringAsFixed(m.marks! % 1 == 0 ? 0 : 1)}'
                      ' / ${m.maxMarks.toStringAsFixed(0)}',
                      style: text.titleMedium?.copyWith(
                        fontWeight: FontWeight.w600,
                      ),
                    ),
            ),
          ),
        Padding(
          padding: const EdgeInsets.all(8),
          child: Text(
            'Marks are one part of how you are doing. If results are worrying '
            'you, talking to someone helps: try the companion chat or your '
            'counsellor.',
            style: text.bodySmall,
            textAlign: TextAlign.center,
          ),
        ),
      ],
    );
  }
}

class _Timetable extends StatelessWidget {
  const _Timetable(this.exams);
  final List<TimetableExam> exams;

  @override
  Widget build(BuildContext context) {
    if (exams.isEmpty) {
      return _empty(context, Icons.event_note_outlined, 'No upcoming exams.');
    }
    final text = Theme.of(context).textTheme;
    final today = DateUtils.dateOnly(DateTime.now());
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 96),
      children: [
        for (final e in exams)
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Row(
                children: [
                  Column(
                    children: [
                      Text(
                        '${e.examDate.day}',
                        style: text.headlineSmall?.copyWith(
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                      Text(
                        MaterialLocalizations.of(context)
                            .formatShortMonthDay(e.examDate)
                            .split(' ')
                            .first,
                        style: text.labelMedium,
                      ),
                    ],
                  ),
                  const SizedBox(width: 16),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          '${e.courseCode} · ${e.title}',
                          style: text.titleSmall,
                        ),
                        Text(e.courseName, style: text.bodySmall),
                        const SizedBox(height: 4),
                        Text(
                          [
                            _kindLabel[e.kind] ?? 'Exam',
                            if (e.startTime != null)
                              '${_time(e.startTime)}${e.endTime == null ? '' : ' – ${_time(e.endTime)}'}',
                            if (e.venue != null) e.venue!,
                            'max ${e.maxMarks.toStringAsFixed(0)}',
                          ].join(' · '),
                          style: text.bodySmall,
                        ),
                      ],
                    ),
                  ),
                  _Countdown(days: e.examDate.difference(today).inDays),
                ],
              ),
            ),
          ),
      ],
    );
  }
}

class _Countdown extends StatelessWidget {
  const _Countdown({required this.days});
  final int days;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final label = days <= 0
        ? 'Today'
        : days == 1
        ? 'Tomorrow'
        : 'in $days days';
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(
        color: days <= 2 ? scheme.errorContainer : scheme.secondaryContainer,
        borderRadius: BorderRadius.circular(20),
      ),
      child: Text(label, style: const TextStyle(fontSize: 12)),
    );
  }
}

class _Notices extends StatelessWidget {
  const _Notices(this.notices);
  final List<Notice> notices;

  @override
  Widget build(BuildContext context) {
    if (notices.isEmpty) {
      return _empty(context, Icons.campaign_outlined, 'No notices yet.');
    }
    final text = Theme.of(context).textTheme;
    final scheme = Theme.of(context).colorScheme;
    const icons = {
      'urgent': Icons.priority_high_rounded,
      'exam': Icons.edit_calendar_outlined,
      'event': Icons.celebration_outlined,
      'general': Icons.campaign_outlined,
    };
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 96),
      children: [
        for (final n in notices)
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Icon(
                    icons[n.kind] ?? Icons.campaign_outlined,
                    color: n.kind == 'urgent' ? scheme.error : scheme.primary,
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(n.title, style: text.titleSmall),
                        const SizedBox(height: 4),
                        Text(n.body),
                        const SizedBox(height: 6),
                        Text(
                          MaterialLocalizations.of(context)
                              .formatMediumDate(n.createdAt),
                          style: text.bodySmall,
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
          ),
      ],
    );
  }
}
