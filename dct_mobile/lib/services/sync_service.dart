import 'dart:convert';
import 'package:connectivity_plus/connectivity_plus.dart';
import 'package:drift/drift.dart' show Value, OrderingTerm, ComparableExpr;
import '../database/database.dart';
import 'api_service.dart';

class SyncService {
  final _api = ApiService();
  final _db = AppDatabase();

  /// Process all pending sync queue items.
  /// Uses exponential backoff: min(30 * 2^retryCount, 600) seconds.
  Future<void> syncNow() async {
    await _api.ensureInitialized();
    final connectivity = await Connectivity().checkConnectivity();
    if (connectivity == ConnectivityResult.none) return;

    final pending = await (_db.select(_db.syncQueue)
          ..where((q) => q.nextRetryAt.isSmallerOrEqualValue(DateTime.now()))
          ..orderBy([(q) => OrderingTerm.asc(q.id)]))
        .get();

    for (final item in pending) {
      try {
        if (item.recordType == 'submission') {
          await _syncSubmission(item);
        } else if (item.recordType == 'issue_report') {
          await _syncIssueReport(item);
        }
        // Remove from queue on success
        await (_db.delete(_db.syncQueue)..where((q) => q.id.equals(item.id))).go();
      } catch (e) {
        final newRetry = item.retryCount + 1;
        final backoffSeconds = (30 * (1 << newRetry)).clamp(30, 600);
        final nextRetry = DateTime.now().add(Duration(seconds: backoffSeconds));

        await (_db.update(_db.syncQueue)..where((q) => q.id.equals(item.id))).write(
          SyncQueueCompanion(
            retryCount: Value(newRetry),
            nextRetryAt: Value(nextRetry),
            lastError: Value(e.toString()),
          ),
        );

        // Mark as sync_failed after 5 retries
        if (newRetry >= 5) {
          await (_db.update(_db.localSubmissions)
                ..where((s) => s.id.equals(item.recordId)))
              .write(const LocalSubmissionsCompanion(syncStatus: Value('sync_failed')));
          await (_db.delete(_db.syncQueue)..where((q) => q.id.equals(item.id))).go();
        }
      }
    }
  }

  Future<void> _syncSubmission(SyncQueueData item) async {
    final sub = await (_db.select(_db.localSubmissions)
          ..where((s) => s.id.equals(item.recordId)))
        .getSingleOrNull();
    if (sub == null) return;

    await _api.dio.post('/agent/submissions/sync/', data: {
      'submissions': [
        {
          'id': sub.id,
          'local_id': sub.id,
          'form': sub.formId,
          'data': jsonDecode(sub.data),
          'submitted_at': sub.createdAt.toIso8601String(),
        }
      ]
    });

    // After a successful sync, reset verificationStatus to 'pending' so the
    // UI shows the submission is awaiting review again (covers resubmissions).
    await (_db.update(_db.localSubmissions)..where((s) => s.id.equals(sub.id))).write(
      LocalSubmissionsCompanion(
        syncStatus: const Value('synced'),
        syncedAt: Value(DateTime.now()),
        verificationStatus: const Value('pending'),
      ),
    );
  }

  Future<void> _syncIssueReport(SyncQueueData item) async {
    final report = await (_db.select(_db.localIssueReports)
          ..where((r) => r.id.equals(item.recordId)))
        .getSingleOrNull();
    if (report == null) return;

    await _api.dio.post('/agent/reports/', data: {
      'title': report.title,
      'description': report.description,
    });

    await (_db.update(_db.localIssueReports)..where((r) => r.id.equals(report.id)))
        .write(const LocalIssueReportsCompanion(syncStatus: Value('synced')));
  }
}
