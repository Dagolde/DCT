import 'dart:io';
import 'package:drift/drift.dart';
import 'package:drift/native.dart';
import 'package:path_provider/path_provider.dart';
import 'package:path/path.dart' as p;

part 'database.g.dart';

// ── Tables ────────────────────────────────────────────────────────────────────

class LocalSubmissions extends Table {
  TextColumn get id => text()();                          // client UUID
  TextColumn get formId => text()();
  TextColumn get formTitle => text()();
  TextColumn get data => text()();                        // JSON string
  TextColumn get syncStatus => text().withDefault(const Constant('pending_sync'))();
  TextColumn get verificationStatus => text().withDefault(const Constant('pending'))();
  TextColumn get rejectionReason => text().nullable()();
  DateTimeColumn get createdAt => dateTime().withDefault(currentDateAndTime)();
  DateTimeColumn get syncedAt => dateTime().nullable()();

  @override
  Set<Column> get primaryKey => {id};
}

class LocalIssueReports extends Table {
  TextColumn get id => text()();
  TextColumn get title => text()();
  TextColumn get description => text()();
  TextColumn get status => text().withDefault(const Constant('open'))();
  TextColumn get syncStatus => text().withDefault(const Constant('pending_sync'))();
  TextColumn get resolutionNote => text().nullable()();
  DateTimeColumn get createdAt => dateTime().withDefault(currentDateAndTime)();

  @override
  Set<Column> get primaryKey => {id};
}

class SyncQueue extends Table {
  IntColumn get id => integer().autoIncrement()();
  TextColumn get recordType => text()();   // submission | issue_report
  TextColumn get recordId => text()();
  IntColumn get retryCount => integer().withDefault(const Constant(0))();
  DateTimeColumn get nextRetryAt => dateTime().withDefault(currentDateAndTime)();
  TextColumn get lastError => text().nullable()();
}

class CachedForms extends Table {
  TextColumn get id => text()();
  TextColumn get title => text()();
  TextColumn get schema => text()();       // JSON string
  DateTimeColumn get cachedAt => dateTime().withDefault(currentDateAndTime)();

  @override
  Set<Column> get primaryKey => {id};
}

// ── Database ──────────────────────────────────────────────────────────────────

@DriftDatabase(tables: [LocalSubmissions, LocalIssueReports, SyncQueue, CachedForms])
class AppDatabase extends _$AppDatabase {
  AppDatabase() : super(_openConnection());

  @override
  int get schemaVersion => 1;

  // Sync queue helpers
  Future<int> computeBackoff(int retryCount) async {
    final seconds = (30 * (1 << retryCount)).clamp(30, 600);
    return seconds;
  }
}

LazyDatabase _openConnection() {
  return LazyDatabase(() async {
    final dbFolder = await getApplicationDocumentsDirectory();
    final file = File(p.join(dbFolder.path, 'dct.sqlite'));
    return NativeDatabase.createInBackground(file);
  });
}
