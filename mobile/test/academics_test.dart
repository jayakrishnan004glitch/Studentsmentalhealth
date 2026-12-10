import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mh_companion/api/academics_api.dart';
import 'package:mh_companion/core/providers.dart';
import 'package:mh_companion/features/academics/academics_screen.dart';

class FakeAcademicsApi implements AcademicsApi {
  @override
  Future<StudentAcademics> mine() async => StudentAcademics.fromJson({
    'department': 'CSE',
    'year': 3,
    'attendance': [
      {
        'course_id': 1,
        'code': 'CST301',
        'name': 'Formal Languages',
        'attended': 6,
        'total': 10,
        'attendance_pct': 60.0,
      },
      {
        'course_id': 2,
        'code': 'CST303',
        'name': 'Networks',
        'attended': 9,
        'total': 10,
        'attendance_pct': 90.0,
      },
    ],
    'marks': [
      {
        'exam_id': 1,
        'title': 'Series Test 1',
        'kind': 'series_test',
        'course_code': 'CST301',
        'course_name': 'Formal Languages',
        'exam_date': '2026-12-01',
        'max_marks': 50.0,
        'marks': 42.5,
        'absent': false,
        'class_average': 35.0,
      },
    ],
    'timetable': [
      {
        'id': 2,
        'course_id': 1,
        'course_code': 'CST301',
        'course_name': 'Formal Languages',
        'department': 'CSE',
        'year': 3,
        'title': 'Series Test 2',
        'kind': 'series_test',
        'max_marks': 50.0,
        'exam_date': '2099-01-15',
        'start_time': '09:30:00',
        'end_time': '11:00:00',
        'venue': 'Room 204',
        'published': true,
        'results_published': false,
        'marks_entered': 0,
        'class_average': null,
      },
    ],
    'notices': [
      {
        'id': 1,
        'title': 'College closed Friday',
        'body': 'Holiday.',
        'kind': 'event',
        'department': null,
        'year': null,
        'created_at': '2026-12-09T10:00:00Z',
      },
    ],
  });
}

void main() {
  test('classesToRecover: consecutive classes needed to reach 75%', () {
    final c = CourseAttendance('X', 'X', 6, 10, 60);
    expect(c.classesToRecover, 6); // (6+6)/(10+6) = 75%
    expect(CourseAttendance('Y', 'Y', 9, 10, 90).classesToRecover, 0);
  });

  testWidgets('Shows attendance warning, marks, timetable and notices', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(1080, 2400);
    tester.view.devicePixelRatio = 2.0;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          academicsApiProvider.overrideWithValue(FakeAcademicsApi()),
          signedInProvider.overrideWithValue(true),
        ],
        child: const MaterialApp(home: AcademicsScreen()),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.byKey(const ValueKey('attendance-warning')), findsOneWidget);
    expect(find.textContaining('below 75% in CST301'), findsOneWidget);
    expect(
      find.textContaining('attend the next 6 to reach 75%'),
      findsOneWidget,
    );
    expect(find.text('90.0%'), findsOneWidget);

    await tester.tap(find.text('Marks'));
    await tester.pumpAndSettle();
    expect(find.text('42.5 / 50'), findsOneWidget);
    expect(find.textContaining('class average 35.0'), findsOneWidget);

    await tester.tap(find.text('Timetable'));
    await tester.pumpAndSettle();
    expect(find.text('CST301 · Series Test 2'), findsOneWidget);
    expect(
      find.textContaining('9:30 AM – 11:00 AM · Room 204'),
      findsOneWidget,
    );

    await tester.tap(find.text('Notices'));
    await tester.pumpAndSettle();
    expect(find.text('College closed Friday'), findsOneWidget);
  });
}
