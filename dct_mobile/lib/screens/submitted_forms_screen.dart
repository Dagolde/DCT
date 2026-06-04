import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:drift/drift.dart' show OrderingTerm, Value;
import '../database/database.dart';
import '../services/api_service.dart';
import 'forms_screen.dart';

// ── Submitted Forms List (Tasks 28.1, 28.2) ───────────────────────────────────

class SubmittedFormsScreen extends StatefulWidget {
  const SubmittedFormsScreen({super.key});

  @override
  State<SubmittedFormsScreen> createState() => _SubmittedFormsScreenState();
}

class _SubmittedFormsScreenState extends State<SubmittedFormsScreen> {
  final _db = AppDatabase();
  final _api = ApiService();
  List<LocalSubmission> _submissions = [];

  @override
  void initState() {
    super.initState();
    _load();
    _syncStatuses();
  }

  Future<void> _load() async {
    final subs = await (_db.select(_db.localSubmissions)
          ..orderBy([(s) => OrderingTerm.desc(s.createdAt)]))
        .get();
    setState(() => _submissions = subs);
  }

  /// Sync verification statuses from server
  Future<void> _syncStatuses() async {
    try {
      await _api.ensureInitialized();
      final r = await _api.dio.get('/agent/submissions/');
      final serverSubs = List<Map<String, dynamic>>.from(
        r.data is List ? r.data : (r.data['results'] ?? []),
      );
      for (final s in serverSubs) {
        final reviews = s['reviews'] as List? ?? [];
        final lastComment = reviews.isNotEmpty
            ? reviews.last['comment'] as String?
            : null;
        await (_db.update(_db.localSubmissions)
              ..where((sub) => sub.id.equals(s['id'] as String)))
            .write(LocalSubmissionsCompanion(
          verificationStatus: Value(s['status'] as String),
          rejectionReason: Value(lastComment),
        ));
      }
      _load();
    } catch (_) {}
  }

  Color _statusColor(String status) {
    switch (status) {
      case 'accepted':
        return Colors.green;
      case 'rejected':
        return Colors.red;
      default:
        return Colors.amber;
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_submissions.isEmpty) {
      return const Center(child: Text('No submitted forms yet.'));
    }
    return RefreshIndicator(
      onRefresh: () async {
        await _syncStatuses();
      },
      child: ListView.builder(
        padding: const EdgeInsets.all(16),
        itemCount: _submissions.length,
        itemBuilder: (_, i) {
          final s = _submissions[i];
          return Card(
            margin: const EdgeInsets.only(bottom: 12),
            child: ListTile(
              leading: CircleAvatar(
                backgroundColor: _statusColor(s.verificationStatus),
                radius: 8,
              ),
              title: Text(
                s.formTitle,
                style: const TextStyle(fontWeight: FontWeight.bold),
              ),
              subtitle: Text(
                '${s.verificationStatus} • ${s.createdAt.toLocal().toString().substring(0, 16)}',
              ),
              trailing: s.verificationStatus == 'rejected'
                  ? const Icon(Icons.edit, color: Colors.red, size: 20)
                  : s.verificationStatus == 'accepted'
                      ? const Icon(Icons.check_circle, color: Colors.green, size: 20)
                      : null,
              onTap: () => Navigator.push(
                context,
                MaterialPageRoute(
                  builder: (_) => SubmissionDetailScreen(submission: s),
                ),
              ),
            ),
          );
        },
      ),
    );
  }
}

// ── Submission Detail (Tasks 28.2, 28.3, 28.4) ───────────────────────────────

class SubmissionDetailScreen extends StatefulWidget {
  final LocalSubmission submission;
  const SubmissionDetailScreen({super.key, required this.submission});

  @override
  State<SubmissionDetailScreen> createState() => _SubmissionDetailScreenState();
}

class _SubmissionDetailScreenState extends State<SubmissionDetailScreen> {
  bool _checkingForm = false;
  /// Field id → label map loaded from the cached form schema.
  Map<String, String> _fieldLabels = {};

  @override
  void initState() {
    super.initState();
    _loadFieldLabels();
  }

  Future<void> _loadFieldLabels() async {
    try {
      final db = AppDatabase();
      final cached = await (db.select(db.cachedForms)
            ..where((f) => f.id.equals(widget.submission.formId)))
          .getSingleOrNull();
      if (cached == null) return;
      final schema = jsonDecode(cached.schema) as Map<String, dynamic>;
      final fields = List<Map<String, dynamic>>.from(schema['fields'] ?? []);
      final labels = <String, String>{};
      for (final f in fields) {
        final id = f['id'] as String? ?? '';
        final label = (f['label'] as String? ?? '').trim();
        if (id.isNotEmpty) {
          labels[id] = label.isNotEmpty ? label : id;
        }
      }
      if (mounted) setState(() => _fieldLabels = labels);
    } catch (_) {}
  }

  Future<void> _openEdit(BuildContext context) async {
    setState(() => _checkingForm = true);
    try {
      final api = ApiService();
      await api.ensureInitialized();

      // Check if the form is still published
      final r = await api.dio.get('/agent/forms/${widget.submission.formId}/');
      final form = r.data as Map<String, dynamic>;
      final status = form['status'] as String? ?? '';

      if (!context.mounted) return;

      if (status != 'published') {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('This form is no longer published and cannot be edited.'),
            backgroundColor: Colors.red,
          ),
        );
        return;
      }

      // Parse existing answers to pre-fill the form
      Map<String, dynamic> existingAnswers = {};
      try {
        existingAnswers = jsonDecode(widget.submission.data) as Map<String, dynamic>;
      } catch (_) {}

      if (!context.mounted) return;

      await Navigator.push(
        context,
        MaterialPageRoute(
          builder: (_) => FormCollectionScreen(
            form: form,
            initialAnswers: existingAnswers,
            existingSubmissionId: widget.submission.id,
          ),
        ),
      );

      // Refresh after returning
      if (context.mounted) Navigator.pop(context);
    } on Exception catch (e) {
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('Could not load form: ${ApiService.formatError(e)}'),
            backgroundColor: Colors.red,
          ),
        );
      }
    } finally {
      if (mounted) setState(() => _checkingForm = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final data = jsonDecode(widget.submission.data) as Map<String, dynamic>;
    final isRejected = widget.submission.verificationStatus == 'rejected';
    final isAccepted = widget.submission.verificationStatus == 'accepted';

    return Scaffold(
      appBar: AppBar(title: Text(widget.submission.formTitle)),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          // Status banner
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: isAccepted
                  ? Colors.green[50]
                  : isRejected
                      ? Colors.red[50]
                      : Colors.amber[50],
              borderRadius: BorderRadius.circular(8),
            ),
            child: Text(
              isAccepted
                  ? '✓ Accepted'
                  : isRejected
                      ? '✗ Rejected'
                      : '⏳ Pending Review',
              style: TextStyle(
                color: isAccepted
                    ? Colors.green[800]
                    : isRejected
                        ? Colors.red[800]
                        : Colors.amber[800],
                fontWeight: FontWeight.bold,
              ),
            ),
          ),

          // Rejection reason (Task 28.3)
          if (isRejected) ...[
            const SizedBox(height: 8),
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: Colors.red[50],
                borderRadius: BorderRadius.circular(8),
              ),
              child: Text(
                'Reason: ${widget.submission.rejectionReason ?? "No reason provided"}',
                style: const TextStyle(color: Colors.red),
              ),
            ),
          ],

          const SizedBox(height: 16),

          // Field values — look up the human-readable label from the cached schema.
          ...data.entries.map((e) {
            final label = _fieldLabels[e.key] ?? e.key;
            return Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      label,
                      style: const TextStyle(fontSize: 12, color: Colors.grey),
                    ),
                    const SizedBox(height: 4),
                    // Show image preview for base64 photo fields
                    if (e.value is String &&
                        (e.value as String).length > 100)
                      ClipRRect(
                        borderRadius: BorderRadius.circular(8),
                        child: Image.memory(
                          Uri.parse('data:image/jpeg;base64,${e.value}')
                                  .data
                                  ?.contentAsBytes() ??
                              base64Decode(e.value as String),
                          height: 160,
                          fit: BoxFit.cover,
                          errorBuilder: (_, __, ___) => Text(
                            e.value.toString(),
                            style: const TextStyle(fontSize: 16),
                          ),
                        ),
                      )
                    else
                      Text(
                        e.value.toString(),
                        style: const TextStyle(fontSize: 16),
                      ),
                    const Divider(),
                  ],
                ),
            );
          }),

          // Edit & Resubmit button — only for rejected submissions
          if (isRejected) ...[
            const SizedBox(height: 8),
            ElevatedButton.icon(
              onPressed: _checkingForm ? null : () => _openEdit(context),
              icon: _checkingForm
                  ? const SizedBox(
                      width: 18,
                      height: 18,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Icon(Icons.edit),
              label: Text(_checkingForm ? 'Loading form…' : 'Edit & Resubmit'),
              style: ElevatedButton.styleFrom(
                backgroundColor: Colors.red,
                foregroundColor: Colors.white,
              ),
            ),
          ],
        ],
      ),
    );
  }
}
