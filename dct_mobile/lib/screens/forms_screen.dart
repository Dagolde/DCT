import 'dart:convert';
import 'dart:io';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:uuid/uuid.dart';
import 'package:drift/drift.dart' show OrderingTerm;
import '../services/api_service.dart';
import '../services/sync_service.dart';
import '../services/location_service.dart';
import '../database/database.dart';

// ── Forms List Screen (Task 27.1) ─────────────────────────────────────────────

class FormsScreen extends StatefulWidget {
  const FormsScreen({super.key});

  @override
  State<FormsScreen> createState() => _FormsScreenState();
}

class _FormsScreenState extends State<FormsScreen> {
  final _api = ApiService();
  final _db = AppDatabase();
  List<Map<String, dynamic>> _forms = [];
  List<LocalSubmission> _drafts = [];
  bool _loading = true;
  String _error = '';

  @override
  void initState() {
    super.initState();
    _loadForms();
    _loadDrafts();
  }

  /// Load incomplete (pending_sync, not yet submitted) local submissions as drafts
  Future<void> _loadDrafts() async {
    final drafts = await (_db.select(_db.localSubmissions)
          ..where((s) => s.syncStatus.equals('pending_sync'))
          ..orderBy([(s) => OrderingTerm.desc(s.createdAt)]))
        .get();
    if (mounted) setState(() => _drafts = drafts);
  }

  Future<void> _loadForms() async {
    setState(() {
      _loading = true;
      _error = '';
    });
    try {
      await _api.ensureInitialized();
      final r = await _api.dio.get('/agent/forms/');
      final forms = List<Map<String, dynamic>>.from(
        r.data is List ? r.data : (r.data['results'] ?? []),
      );
      // Cache schemas locally
      final db = AppDatabase();
      for (final f in forms) {
        await db.into(db.cachedForms).insertOnConflictUpdate(
          CachedFormsCompanion.insert(
            id: '${f['id']}',
            title: f['title'] as String,
            schema: jsonEncode(f['schema'] ?? {}),
          ),
        );
      }
      if (!mounted) return;
      setState(() {
        _forms = forms;
        _loading = false;
      });
      _loadDrafts(); // refresh drafts after forms load
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _loading = false;
        _error = ApiService.formatError(e);
      });
    }
  }

  /// Resume a draft — find the form schema from cache and open FormCollectionScreen
  Future<void> _resumeDraft(LocalSubmission draft) async {
    // Try to find the form in the server list first
    Map<String, dynamic>? form = _forms.cast<Map<String, dynamic>?>().firstWhere(
      (f) => f!['id'].toString() == draft.formId,
      orElse: () => null,
    );

    // Fall back to local cache
    if (form == null) {
      final cached = await (_db.select(_db.cachedForms)
            ..where((f) => f.id.equals(draft.formId)))
          .getSingleOrNull();
      if (cached != null) {
        form = {
          'id': cached.id,
          'title': cached.title,
          'schema': jsonDecode(cached.schema),
        };
      }
    }

    if (form == null) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Could not load form schema. Try refreshing.')),
        );
      }
      return;
    }

    // Parse existing partial answers
    Map<String, dynamic> existingAnswers = {};
    try {
      existingAnswers = jsonDecode(draft.data) as Map<String, dynamic>;
    } catch (_) {}

    if (!mounted) return;

    await Navigator.push(
      context,
      MaterialPageRoute(
        builder: (_) => FormCollectionScreen(
          form: form!,
          initialAnswers: existingAnswers,
          existingSubmissionId: draft.id,
          resumeDraft: true, // start at first unanswered field
        ),
      ),
    );

    // Refresh drafts after returning
    _loadDrafts();
  }

  /// Delete a draft after confirming
  Future<void> _deleteDraft(LocalSubmission draft) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (_) => AlertDialog(
        title: const Text('Delete Draft'),
        content: Text('Delete the draft for "${draft.formTitle}"? This cannot be undone.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Cancel')),
          TextButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Delete', style: TextStyle(color: Colors.red)),
          ),
        ],
      ),
    );
    if (confirmed == true) {
      await (_db.delete(_db.localSubmissions)..where((s) => s.id.equals(draft.id))).go();
      await (_db.delete(_db.syncQueue)..where((q) => q.recordId.equals(draft.id))).go();
      _loadDrafts();
    }
  }

  void _startForm(Map<String, dynamic> form) {
    showDialog(
      context: context,
      builder: (_) => AlertDialog(
        title: Text(form['title'] as String),
        content: const Text('Ready to start data collection?'),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Cancel'),
          ),
          ElevatedButton(
            onPressed: () {
              Navigator.pop(context);
              Navigator.push(
                context,
                MaterialPageRoute(
                  builder: (_) => FormCollectionScreen(form: form),
                ),
              );
            },
            child: const Text('Start Form Collection'),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    if (_loading) return const Center(child: CircularProgressIndicator());
    if (_error.isNotEmpty) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Text(_error, textAlign: TextAlign.center, style: const TextStyle(color: Colors.red)),
              const SizedBox(height: 16),
              ElevatedButton(onPressed: _loadForms, child: const Text('Retry')),
            ],
          ),
        ),
      );
    }
    if (_forms.isEmpty) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              const Text('No published forms assigned to you yet.'),
              const SizedBox(height: 8),
              const Text(
                'Ask your org admin to publish a form (or run seed_mobile_test on the backend).',
                textAlign: TextAlign.center,
                style: TextStyle(color: Colors.grey, fontSize: 13),
              ),
              const SizedBox(height: 16),
              ElevatedButton(onPressed: _loadForms, child: const Text('Refresh')),
            ],
          ),
        ),
      );
    }

    return RefreshIndicator(
      onRefresh: () async {
        await _loadForms();
      },
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          // ── Drafts section ──────────────────────────────────────────────
          if (_drafts.isNotEmpty) ...[
            Row(
              children: [
                const Icon(Icons.edit_note, size: 18, color: Colors.orange),
                const SizedBox(width: 6),
                Text(
                  'Continue Drafts (${_drafts.length})',
                  style: const TextStyle(
                    fontWeight: FontWeight.bold,
                    fontSize: 15,
                    color: Colors.orange,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            ..._drafts.map((draft) {
              final answeredCount = () {
                try {
                  final data = jsonDecode(draft.data) as Map<String, dynamic>;
                  return data.values.where((v) => v != null && v.toString().isNotEmpty).length;
                } catch (_) {
                  return 0;
                }
              }();
              return Card(
                margin: const EdgeInsets.only(bottom: 10),
                color: Colors.orange[50],
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(12),
                  side: const BorderSide(color: Colors.orange, width: 1),
                ),
                child: ListTile(
                  leading: const Icon(Icons.pending_actions, color: Colors.orange),
                  title: Text(
                    draft.formTitle,
                    style: const TextStyle(fontWeight: FontWeight.bold),
                  ),
                  subtitle: Text(
                    '$answeredCount field(s) filled · ${draft.createdAt.toLocal().toString().substring(0, 16)}',
                    style: const TextStyle(fontSize: 12),
                  ),
                  trailing: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      TextButton(
                        onPressed: () => _resumeDraft(draft),
                        child: const Text('Continue'),
                      ),
                      IconButton(
                        icon: const Icon(Icons.delete_outline, color: Colors.red, size: 20),
                        onPressed: () => _deleteDraft(draft),
                        tooltip: 'Delete draft',
                      ),
                    ],
                  ),
                ),
              );
            }),
            const Divider(height: 24),
          ],

          // ── New forms section ───────────────────────────────────────────
          if (_forms.isNotEmpty) ...[
            const Text(
              'New Forms',
              style: TextStyle(fontWeight: FontWeight.bold, fontSize: 15),
            ),
            const SizedBox(height: 8),
            ..._forms.map((f) => Card(
              margin: const EdgeInsets.only(bottom: 12),
              child: ListTile(
                leading: Container(
                  width: 12,
                  height: 12,
                  decoration: const BoxDecoration(
                    color: Colors.amber,
                    shape: BoxShape.circle,
                  ),
                ),
                title: Text(
                  f['title'] as String,
                  style: const TextStyle(fontWeight: FontWeight.bold),
                ),
                subtitle: const Text('Pending collection'),
                trailing: const Icon(Icons.arrow_forward_ios, size: 16),
                onTap: () => _startForm(f),
              ),
            )),
          ] else if (_drafts.isEmpty) ...[
            const Center(
              child: Padding(
                padding: EdgeInsets.all(24),
                child: Column(
                  children: [
                    Text('No published forms assigned to you yet.'),
                    SizedBox(height: 8),
                    Text(
                      'Ask your org admin to publish a form.',
                      textAlign: TextAlign.center,
                      style: TextStyle(color: Colors.grey, fontSize: 13),
                    ),
                  ],
                ),
              ),
            ),
          ],
        ],
      ),
    );
  }
}

// ── Form Collection Screen (Tasks 27.2, 27.3) ─────────────────────────────────

class FormCollectionScreen extends StatefulWidget {
  final Map<String, dynamic> form;
  /// Pre-filled answers when editing a rejected submission
  final Map<String, dynamic>? initialAnswers;
  /// Existing submission ID to overwrite (edit mode)
  final String? existingSubmissionId;
  /// When true, start at the first unanswered field (resume draft mode)
  final bool resumeDraft;

  const FormCollectionScreen({
    super.key,
    required this.form,
    this.initialAnswers,
    this.existingSubmissionId,
    this.resumeDraft = false,
  });

  @override
  State<FormCollectionScreen> createState() => _FormCollectionScreenState();
}

class _FormCollectionScreenState extends State<FormCollectionScreen> {
  late final Map<String, dynamic> _answers;
  final Map<String, String> _errors = {};
  final Map<String, TextEditingController> _controllers = {};
  int _currentFieldIndex = 0;
  bool _submitting = false;
  bool _capturingLocation = false;
  late final String _submissionId;

  @override
  void initState() {
    super.initState();
    _answers = Map<String, dynamic>.from(widget.initialAnswers ?? {});
    _submissionId = widget.existingSubmissionId ?? const Uuid().v4();
    // Pre-create controllers for all text-based fields so they hold the right value
    final schema = widget.form['schema'] as Map<String, dynamic>? ?? {};
    final fields = List<Map<String, dynamic>>.from(schema['fields'] ?? []);
    for (final f in fields) {
      final id = f['id'] as String? ?? '';
      if (id.isEmpty) continue;
      final type = f['type'] as String? ?? 'text';
      if (['text', 'long_text', 'number', 'date'].contains(type)) {
        _controllers[id] = TextEditingController(
          text: _answers[id]?.toString() ?? '',
        );
      }
    }

    // If resuming a draft, jump to the first unanswered visible field
    if (widget.resumeDraft && _answers.isNotEmpty) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        final visible = _visibleFields;
        for (int i = 0; i < visible.length; i++) {
          final id = visible[i]['id'] as String? ?? '';
          final val = _answers[id];
          final isEmpty = val == null ||
              (val is String && val.isEmpty) ||
              (val is List && val.isEmpty) ||
              (val is Map && val.isEmpty);
          if (isEmpty) {
            if (mounted) setState(() => _currentFieldIndex = i);
            return;
          }
        }
        // All fields answered — go to last so agent can review and submit
        if (visible.isNotEmpty && mounted) {
          setState(() => _currentFieldIndex = visible.length - 1);
        }
      });
    }
  }

  @override
  void dispose() {
    for (final c in _controllers.values) {
      c.dispose();
    }
    super.dispose();
  }

  List<Map<String, dynamic>> get _fields {
    final schema = widget.form['schema'] as Map<String, dynamic>? ?? {};
    return List<Map<String, dynamic>>.from(schema['fields'] ?? []);
  }

  /// Returns only the fields that should be visible given current answers.
  List<Map<String, dynamic>> get _visibleFields {
    return _fields.where((field) => _isFieldVisible(field)).toList();
  }

  /// Evaluates a field's condition against current answers.
  bool _isFieldVisible(Map<String, dynamic> field) {
    final cond = field['condition'] as Map<String, dynamic>?;
    if (cond == null) return true; // no condition → always visible

    final sourceId = cond['fieldId'] as String?;
    final operator = cond['operator'] as String? ?? 'equals';
    final condValue = (cond['value'] as String? ?? '').toLowerCase();

    if (sourceId == null) return true;

    final actualRaw = _answers[sourceId];
    final actual = actualRaw == null ? '' : actualRaw.toString().toLowerCase();

    switch (operator) {
      case 'equals':
        return actual == condValue;
      case 'not_equals':
        return actual != condValue;
      case 'contains':
        return actual.contains(condValue);
      default:
        return true;
    }
  }

  Map<String, dynamic>? get _currentField =>
      _currentFieldIndex < _visibleFields.length ? _visibleFields[_currentFieldIndex] : null;

  /// Save current field value to Drift before advancing (Task 27.2)
  Future<void> _saveFieldAndAdvance(String fieldId, dynamic value) async {
    _answers[fieldId] = value;
    _errors.remove(fieldId);
    final db = AppDatabase();
    await db.into(db.localSubmissions).insertOnConflictUpdate(
      LocalSubmissionsCompanion.insert(
        id: _submissionId,
        formId: '${widget.form['id']}',
        formTitle: widget.form['title'] as String,
        data: jsonEncode(_answers),
      ),
    );
    if (_currentFieldIndex < _visibleFields.length - 1) {
      setState(() => _currentFieldIndex++);
    }
  }

  Future<void> _submit() async {
    // Validate only visible required fields
    final missing = <String>[];
    for (final f in _visibleFields) {
      if (f['required'] == true) {
        final value = _answers[f['id']];
        final empty = value == null ||
            (value is Map && value.isEmpty) ||
            (value is List && value.isEmpty) ||
            value.toString().isEmpty;
        if (empty) missing.add(f['id'] as String);
      }
    }
    if (missing.isNotEmpty) {
      setState(() {
        for (final id in missing) {
          _errors[id] = 'This field is required.';
        }
      });
      return;
    }

    setState(() => _submitting = true);
    final db = AppDatabase();

    // Write final data to Drift
    await db.into(db.localSubmissions).insertOnConflictUpdate(
      LocalSubmissionsCompanion.insert(
        id: _submissionId,
        formId: '${widget.form['id']}',
        formTitle: widget.form['title'] as String,
        data: jsonEncode(_answers),
      ),
    );

    // Add to sync queue
    await db.into(db.syncQueue).insert(
      SyncQueueCompanion.insert(
        recordType: 'submission',
        recordId: _submissionId,
      ),
    );

    // Attempt immediate sync
    await SyncService().syncNow();

    setState(() => _submitting = false);
    if (mounted) Navigator.pop(context);
  }

  Widget _buildField(Map<String, dynamic> field) {
    final id = field['id'] as String;
    final label = field['label'] as String? ?? id;
    final type = field['type'] as String? ?? 'text';
    final hasError = _errors.containsKey(id);

    switch (type) {
      case 'number':
        final numCtrl = _controllers.putIfAbsent(
          id, () => TextEditingController(text: _answers[id]?.toString() ?? ''));
        return TextFormField(
          controller: numCtrl,
          keyboardType: TextInputType.number,
          decoration: InputDecoration(
            labelText: label,
            hintText: 'Enter $label',
            border: const OutlineInputBorder(),
            errorText: hasError ? _errors[id] : null,
          ),
          onChanged: (v) {
            _answers[id] = v;
            _errors.remove(id);
          },
        );
      case 'date':
        final dateCtrl = _controllers.putIfAbsent(
          id, () => TextEditingController(text: _answers[id]?.toString() ?? ''));
        return TextFormField(
          controller: dateCtrl,
          decoration: InputDecoration(
            labelText: label,
            hintText: 'YYYY-MM-DD',
            border: const OutlineInputBorder(),
            errorText: hasError ? _errors[id] : null,
          ),
          onChanged: (v) {
            _answers[id] = v;
            _errors.remove(id);
          },
        );
      case 'select':
        final options = List<String>.from(field['options'] ?? []);
        final currentVal = _answers[id] as String?;
        // Ensure the stored value is actually in the options list
        final validVal = options.contains(currentVal) ? currentVal : null;
        return DropdownButtonFormField<String>(
          value: validVal,
          decoration: InputDecoration(
            labelText: label,
            border: const OutlineInputBorder(),
            errorText: hasError ? _errors[id] : null,
          ),
          items: options
              .map((o) => DropdownMenuItem(value: o, child: Text(o)))
              .toList(),
          onChanged: (v) {
            setState(() {
              _answers[id] = v;
              _errors.remove(id);
            });
          },
        );
      case 'gps':
      case 'location':
        return _buildGpsField(id, label, hasError);
      case 'photo':
      case 'image':
        return _buildPhotoField(id, label, hasError);
      case 'multi_select':
        return _buildMultiSelectField(id, label, field, hasError);
      default:
        final textCtrl = _controllers.putIfAbsent(
          id, () => TextEditingController(text: _answers[id]?.toString() ?? ''));
        return TextFormField(
          controller: textCtrl,
          maxLines: type == 'long_text' ? 4 : 1,
          decoration: InputDecoration(
            labelText: label,
            hintText: 'Enter $label',
            border: const OutlineInputBorder(),
            errorText: hasError ? _errors[id] : null,
          ),
          onChanged: (v) {
            _answers[id] = v;
            _errors.remove(id);
          },
        );
    }
  }

  Widget _buildGpsField(String id, String label, bool hasError) {
    final raw = _answers[id];
    GeoPoint? point;
    if (raw is Map) {
      final lat = raw['latitude'] ?? raw['lat'];
      final lon = raw['longitude'] ?? raw['lon'];
      if (lat != null && lon != null) {
        point = GeoPoint(
          latitude: (lat as num).toDouble(),
          longitude: (lon as num).toDouble(),
        );
      }
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(label, style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 8),
        if (point != null)
          Card(
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('Latitude: ${point.latitude.toStringAsFixed(6)}'),
                  Text('Longitude: ${point.longitude.toStringAsFixed(6)}'),
                ],
              ),
            ),
          )
        else
          const Text(
            'No location captured yet.',
            style: TextStyle(color: Colors.grey),
          ),
        if (hasError)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Text(
              _errors[id]!,
              style: TextStyle(color: Theme.of(context).colorScheme.error),
            ),
          ),
        const SizedBox(height: 12),
        ElevatedButton.icon(
          onPressed: _capturingLocation
              ? null
              : () async {
                  setState(() => _capturingLocation = true);
                  final captured = await LocationService.getCurrentPosition();
                  if (!mounted) return;
                  setState(() => _capturingLocation = false);
                  if (captured == null) {
                    ScaffoldMessenger.of(context).showSnackBar(
                      const SnackBar(
                        content: Text(
                          'Could not get GPS. Enable location permission and GPS.',
                        ),
                      ),
                    );
                    return;
                  }
                  setState(() {
                    _answers[id] = captured.toJson();
                    _errors.remove(id);
                  });
                },
          icon: _capturingLocation
              ? const SizedBox(
                  width: 18,
                  height: 18,
                  child: CircularProgressIndicator(strokeWidth: 2),
                )
              : const Icon(Icons.my_location),
          label: Text(
            _capturingLocation ? 'Getting location…' : 'Capture GPS location',
          ),
        ),
      ],
    );
  }

  // ── Photo / Image field ────────────────────────────────────────────────────
  Widget _buildPhotoField(String id, String label, bool hasError) {
    final existing = _answers[id] as String?; // base64 string or null

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(label, style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 8),
        // Preview
        if (existing != null && existing.isNotEmpty)
          ClipRRect(
            borderRadius: BorderRadius.circular(8),
            child: Image.memory(
              base64Decode(existing),
              height: 200,
              fit: BoxFit.cover,
            ),
          )
        else
          Container(
            height: 140,
            decoration: BoxDecoration(
              color: Colors.grey[100],
              borderRadius: BorderRadius.circular(8),
              border: Border.all(
                color: hasError ? Colors.red : Colors.grey[300]!,
              ),
            ),
            child: const Center(
              child: Icon(Icons.camera_alt, size: 48, color: Colors.grey),
            ),
          ),
        if (hasError)
          Padding(
            padding: const EdgeInsets.only(top: 6),
            child: Text(
              _errors[id]!,
              style: TextStyle(
                  color: Theme.of(context).colorScheme.error, fontSize: 12),
            ),
          ),
        const SizedBox(height: 12),
        ElevatedButton.icon(
          onPressed: () async {
            final picker = ImagePicker();
            final picked = await picker.pickImage(
              source: ImageSource.camera,
              imageQuality: 80,
              maxWidth: 1280,
            );
            if (picked == null) return;
            final bytes = await File(picked.path).readAsBytes();
            final b64 = base64Encode(bytes);
            setState(() {
              _answers[id] = b64;
              _errors.remove(id);
            });
          },
          icon: const Icon(Icons.camera_alt),
          label: Text(existing != null ? 'Retake Photo' : 'Take Photo'),
        ),
        const SizedBox(height: 8),
        OutlinedButton.icon(
          onPressed: () async {
            final picker = ImagePicker();
            final picked = await picker.pickImage(
              source: ImageSource.gallery,
              imageQuality: 80,
              maxWidth: 1280,
            );
            if (picked == null) return;
            final bytes = await File(picked.path).readAsBytes();
            final b64 = base64Encode(bytes);
            setState(() {
              _answers[id] = b64;
              _errors.remove(id);
            });
          },
          icon: const Icon(Icons.photo_library),
          label: const Text('Choose from Gallery'),
        ),
      ],
    );
  }

  // ── Multi-select field ─────────────────────────────────────────────────────
  Widget _buildMultiSelectField(
    String id,
    String label,
    Map<String, dynamic> field,
    bool hasError,
  ) {
    final options = List<String>.from(field['options'] ?? []);
    final selected = List<String>.from(
      (_answers[id] is List) ? _answers[id] as List : [],
    );

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(label, style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 4),
        if (options.isEmpty)
          const Text('No options defined for this field.',
              style: TextStyle(color: Colors.grey))
        else
          ...options.map((option) {
            final isChecked = selected.contains(option);
            return CheckboxListTile(
              value: isChecked,
              title: Text(option),
              contentPadding: EdgeInsets.zero,
              controlAffinity: ListTileControlAffinity.leading,
              onChanged: (checked) {
                setState(() {
                  final updated = List<String>.from(selected);
                  if (checked == true) {
                    updated.add(option);
                  } else {
                    updated.remove(option);
                  }
                  _answers[id] = updated;
                  _errors.remove(id);
                });
              },
            );
          }),
        if (hasError)
          Padding(
            padding: const EdgeInsets.only(top: 4),
            child: Text(
              _errors[id]!,
              style: TextStyle(
                color: Theme.of(context).colorScheme.error,
                fontSize: 12,
              ),
            ),
          ),
      ],
    );
  }

  @override
  Widget build(BuildContext context) {
    final fields = _visibleFields;
    final isLast = _currentFieldIndex == fields.length - 1;

    return Scaffold(
      appBar: AppBar(title: Text(widget.form['title'] as String)),
      body: fields.isEmpty
          ? const Center(child: Text('This form has no fields.'))
          : Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  LinearProgressIndicator(
                    value: (_currentFieldIndex + 1) / fields.length,
                  ),
                  const SizedBox(height: 8),
                  Text(
                    'Field ${_currentFieldIndex + 1} of ${fields.length}',
                    style: const TextStyle(color: Colors.grey),
                  ),
                  const SizedBox(height: 16),
                  if (_currentField != null) _buildField(_currentField!),
                  const Spacer(),
                  Row(
                    children: [
                      if (_currentFieldIndex > 0)
                        TextButton(
                          onPressed: () =>
                              setState(() => _currentFieldIndex--),
                          child: const Text('Back'),
                        ),
                      const Spacer(),
                      ElevatedButton(
                        onPressed: _submitting
                            ? null
                            : () {
                                final id = _currentField!['id'] as String;
                                if (isLast) {
                                  _saveFieldAndAdvance(id, _answers[id] ?? '')
                                      .then((_) => _submit());
                                } else {
                                  _saveFieldAndAdvance(id, _answers[id] ?? '');
                                }
                              },
                        child: _submitting
                            ? const SizedBox(
                                height: 20,
                                width: 20,
                                child: CircularProgressIndicator(strokeWidth: 2),
                              )
                            : Text(isLast ? 'Submit' : 'Next'),
                      ),
                    ],
                  ),
                ],
              ),
            ),
    );
  }
}
