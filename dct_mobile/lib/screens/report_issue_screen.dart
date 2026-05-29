import 'package:flutter/material.dart';
import 'package:drift/drift.dart' show OrderingTerm;
import 'package:uuid/uuid.dart';
import '../database/database.dart';
import '../services/sync_service.dart';

// ── Report Issue Screen (Tasks 29.1, 29.2) ────────────────────────────────────

class ReportIssueScreen extends StatefulWidget {
  const ReportIssueScreen({super.key});

  @override
  State<ReportIssueScreen> createState() => _ReportIssueScreenState();
}

class _ReportIssueScreenState extends State<ReportIssueScreen> {
  final _db = AppDatabase();
  final _titleCtrl = TextEditingController();
  final _descCtrl = TextEditingController();
  bool _submitting = false;
  List<LocalIssueReport> _reports = [];

  @override
  void initState() {
    super.initState();
    _loadReports();
  }

  @override
  void dispose() {
    _titleCtrl.dispose();
    _descCtrl.dispose();
    super.dispose();
  }

  Future<void> _loadReports() async {
    final reports = await (_db.select(_db.localIssueReports)
          ..orderBy([(r) => OrderingTerm.desc(r.createdAt)]))
        .get();
    setState(() => _reports = reports);
  }

  Future<void> _submit() async {
    final title = _titleCtrl.text.trim();
    final desc = _descCtrl.text.trim();

    if (title.isEmpty || title.length > 150) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Title must be 1–150 characters.')),
      );
      return;
    }
    if (desc.isEmpty || desc.length > 2000) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Description must be 1–2000 characters.')),
      );
      return;
    }

    setState(() => _submitting = true);
    final id = const Uuid().v4();

    // Write to Drift (Task 29.1)
    await _db.into(_db.localIssueReports).insert(
      LocalIssueReportsCompanion.insert(
        id: id,
        title: title,
        description: desc,
      ),
    );

    // Add to sync queue
    await _db.into(_db.syncQueue).insert(
      SyncQueueCompanion.insert(
        recordType: 'issue_report',
        recordId: id,
      ),
    );

    // Attempt immediate sync
    await SyncService().syncNow();

    _titleCtrl.clear();
    _descCtrl.clear();
    setState(() => _submitting = false);
    await _loadReports();

    if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Report submitted.')),
      );
    }
  }

  Color _statusColor(String s) {
    switch (s) {
      case 'resolved':
        return Colors.green;
      case 'in_progress':
        return Colors.blue;
      default:
        return Colors.orange;
    }
  }

  String _syncLabel(String syncStatus) {
    switch (syncStatus) {
      case 'synced':
        return '✓ Synced';
      case 'sync_failed':
        return '✗ Sync failed';
      default:
        return '⏳ Pending sync';
    }
  }

  @override
  Widget build(BuildContext context) {
    return SingleChildScrollView(
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'Report an Issue',
            style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold),
          ),
          const SizedBox(height: 16),

          // Title field
          TextField(
            controller: _titleCtrl,
            maxLength: 150,
            decoration: const InputDecoration(
              labelText: 'Title',
              border: OutlineInputBorder(),
            ),
          ),
          const SizedBox(height: 12),

          // Description field
          TextField(
            controller: _descCtrl,
            maxLines: 4,
            maxLength: 2000,
            decoration: const InputDecoration(
              labelText: 'Description',
              border: OutlineInputBorder(),
            ),
          ),
          const SizedBox(height: 12),

          // Submit button
          SizedBox(
            width: double.infinity,
            child: ElevatedButton(
              onPressed: _submitting ? null : _submit,
              style: ElevatedButton.styleFrom(
                padding: const EdgeInsets.symmetric(vertical: 14),
              ),
              child: _submitting
                  ? const SizedBox(
                      height: 20,
                      width: 20,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Text('Submit Report'),
            ),
          ),

          const SizedBox(height: 24),
          const Text(
            'Previous Reports',
            style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
          ),
          const SizedBox(height: 8),

          // Reports list (Task 29.2)
          if (_reports.isEmpty)
            const Text(
              'No reports yet.',
              style: TextStyle(color: Colors.grey),
            )
          else
            ..._reports.map(
              (r) => Card(
                margin: const EdgeInsets.only(bottom: 8),
                child: ListTile(
                  leading: CircleAvatar(
                    backgroundColor: _statusColor(r.status),
                    radius: 8,
                  ),
                  title: Text(r.title),
                  subtitle: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        '${r.status.replaceAll('_', ' ')} • ${_syncLabel(r.syncStatus)}',
                        style: const TextStyle(fontSize: 12),
                      ),
                      if (r.resolutionNote != null)
                        Text(
                          'Resolution: ${r.resolutionNote}',
                          style: const TextStyle(
                            fontSize: 12,
                            color: Colors.green,
                          ),
                        ),
                    ],
                  ),
                  isThreeLine: r.resolutionNote != null,
                ),
              ),
            ),
        ],
      ),
    );
  }
}
