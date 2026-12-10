import 'package:dio/dio.dart';

/// Client for GET /api/v1/me/academics (mirrors backend/app/schemas/academics.py).

class CourseAttendance {
  CourseAttendance(this.code, this.name, this.attended, this.total, this.pct);

  factory CourseAttendance.fromJson(Map<String, dynamic> j) => CourseAttendance(
    j['code'] as String,
    j['name'] as String,
    j['attended'] as int,
    j['total'] as int,
    (j['attendance_pct'] as num?)?.toDouble(),
  );

  final String code;
  final String name;
  final int attended;
  final int total;
  final double? pct;

  bool get low => pct != null && pct! < 75;

  /// Classes in a row needed to get back to 75% (if below).
  int get classesToRecover {
    if (!low) return 0;
    // (attended + n) / (total + n) >= 0.75  =>  n >= 3*total - 4*attended
    return 3 * total - 4 * attended;
  }
}

class StudentMark {
  StudentMark({
    required this.title,
    required this.kind,
    required this.courseCode,
    required this.courseName,
    required this.examDate,
    required this.maxMarks,
    required this.marks,
    required this.absent,
    required this.classAverage,
  });

  factory StudentMark.fromJson(Map<String, dynamic> j) => StudentMark(
    title: j['title'] as String,
    kind: j['kind'] as String,
    courseCode: j['course_code'] as String,
    courseName: j['course_name'] as String,
    examDate: DateTime.parse(j['exam_date'] as String),
    maxMarks: (j['max_marks'] as num).toDouble(),
    marks: (j['marks'] as num?)?.toDouble(),
    absent: j['absent'] as bool,
    classAverage: (j['class_average'] as num?)?.toDouble(),
  );

  final String title;
  final String kind;
  final String courseCode;
  final String courseName;
  final DateTime examDate;
  final double maxMarks;
  final double? marks;
  final bool absent;
  final double? classAverage;
}

class TimetableExam {
  TimetableExam({
    required this.title,
    required this.kind,
    required this.courseCode,
    required this.courseName,
    required this.examDate,
    required this.startTime,
    required this.endTime,
    required this.venue,
    required this.maxMarks,
  });

  factory TimetableExam.fromJson(Map<String, dynamic> j) => TimetableExam(
    title: j['title'] as String,
    kind: j['kind'] as String,
    courseCode: j['course_code'] as String,
    courseName: j['course_name'] as String,
    examDate: DateTime.parse(j['exam_date'] as String),
    startTime: j['start_time'] as String?,
    endTime: j['end_time'] as String?,
    venue: j['venue'] as String?,
    maxMarks: (j['max_marks'] as num).toDouble(),
  );

  final String title;
  final String kind;
  final String courseCode;
  final String courseName;
  final DateTime examDate;
  final String? startTime; // "HH:MM:SS"
  final String? endTime;
  final String? venue;
  final double maxMarks;
}

class Notice {
  Notice(this.title, this.body, this.kind, this.createdAt);

  factory Notice.fromJson(Map<String, dynamic> j) => Notice(
    j['title'] as String,
    j['body'] as String,
    j['kind'] as String,
    DateTime.parse(j['created_at'] as String).toLocal(),
  );

  final String title;
  final String body;
  final String kind; // general | exam | event | urgent
  final DateTime createdAt;
}

class StudentAcademics {
  StudentAcademics({
    required this.department,
    required this.year,
    required this.attendance,
    required this.marks,
    required this.timetable,
    required this.notices,
  });

  factory StudentAcademics.fromJson(Map<String, dynamic> j) => StudentAcademics(
    department: j['department'] as String?,
    year: j['year'] as int?,
    attendance: [
      for (final a in j['attendance'] as List<dynamic>)
        CourseAttendance.fromJson(a as Map<String, dynamic>),
    ],
    marks: [
      for (final m in j['marks'] as List<dynamic>)
        StudentMark.fromJson(m as Map<String, dynamic>),
    ],
    timetable: [
      for (final e in j['timetable'] as List<dynamic>)
        TimetableExam.fromJson(e as Map<String, dynamic>),
    ],
    notices: [
      for (final n in j['notices'] as List<dynamic>)
        Notice.fromJson(n as Map<String, dynamic>),
    ],
  );

  final String? department;
  final int? year;
  final List<CourseAttendance> attendance;
  final List<StudentMark> marks;
  final List<TimetableExam> timetable;
  final List<Notice> notices;
}

abstract interface class AcademicsApi {
  Future<StudentAcademics> mine();
}

class DioAcademicsApi implements AcademicsApi {
  DioAcademicsApi(this._dio);
  final Dio _dio;

  @override
  Future<StudentAcademics> mine() async {
    final res = await _dio.get<Map<String, dynamic>>('/api/v1/me/academics');
    return StudentAcademics.fromJson(res.data!);
  }
}
