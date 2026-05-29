import 'package:flutter/material.dart';
import 'package:dio/dio.dart';
import '../services/api_service.dart';
import '../services/background_sync.dart';
import '../widgets/dct_app_icon.dart';
import 'dashboard_screen.dart';

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _formKey = GlobalKey<FormState>();
  final _orgSlugCtrl = TextEditingController();
  final _usernameCtrl = TextEditingController();
  final _passwordCtrl = TextEditingController();
  final _apiUrlCtrl = TextEditingController();
  final _apiService = ApiService();

  bool _loading = false;
  bool _testingConnection = false;
  bool _showApiSettings = false;
  String _error = '';
  String _connectionStatus = '';
  int _failedAttempts = 0;
  DateTime? _lockedUntil;

  bool get _isLocked => _lockedUntil != null && DateTime.now().isBefore(_lockedUntil!);

  String get _lockMessage {
    if (!_isLocked) return '';
    final remaining = _lockedUntil!.difference(DateTime.now());
    final minutes = remaining.inMinutes + 1;
    return 'Account locked. Try again in $minutes minute(s).';
  }

  @override
  void initState() {
    super.initState();
    _initApi();
  }

  Future<void> _initApi() async {
    await _apiService.ensureInitialized();
    final url = await _apiService.getBaseUrl();
    if (mounted) _apiUrlCtrl.text = url;
  }

  Future<void> _testConnection() async {
    setState(() {
      _testingConnection = true;
      _connectionStatus = '';
    });
    try {
      await _apiService.setBaseUrl(_apiUrlCtrl.text.trim());
      await _apiService.ping();
      setState(() {
        _connectionStatus = 'Connected to ${_apiService.baseUrl}';
      });
    } catch (e) {
      setState(() {
        _connectionStatus = ApiService.formatError(e);
      });
    } finally {
      setState(() => _testingConnection = false);
    }
  }

  Future<void> _login() async {
    if (_isLocked) return;
    if (!_formKey.currentState!.validate()) return;

    setState(() { _loading = true; _error = ''; });

    try {
      await _apiService.setBaseUrl(_apiUrlCtrl.text.trim());
      final response = await _apiService.dio.post('/auth/agent/login/', data: {
        'org_slug': _orgSlugCtrl.text.trim(),
        'username': _usernameCtrl.text.trim(),
        'password': _passwordCtrl.text,
      });

      await _apiService.saveTokens(
        response.data['access'] as String,
        response.data['refresh'] as String,
      );

      _failedAttempts = 0;
      _lockedUntil = null;

      try {
        await BackgroundSyncService.registerPeriodicSync();
      } catch (_) {}

      if (mounted) {
        Navigator.of(context).pushReplacement(
          MaterialPageRoute(builder: (_) => const DashboardScreen()),
        );
      }
    } on DioException catch (e) {
      _failedAttempts++;
      if (_failedAttempts >= 5) {
        _lockedUntil = DateTime.now().add(const Duration(minutes: 15));
        _failedAttempts = 0;
      }
      setState(() { _error = ApiService.formatError(e); });
    } catch (e) {
      setState(() { _error = ApiService.formatError(e); });
    } finally {
      setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.grey[100],
      body: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: Card(
            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
            child: Padding(
              padding: const EdgeInsets.all(24),
              child: Form(
                key: _formKey,
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    const DctAppIcon(size: 88),
                    const SizedBox(height: 16),
                    const Text('DCT', style: TextStyle(fontSize: 28, fontWeight: FontWeight.bold)),
                    const SizedBox(height: 4),
                    const Text('Data Collection Tool', style: TextStyle(color: Colors.grey)),
                    const SizedBox(height: 8),
                    Text(
                      'Agent sign in',
                      style: TextStyle(color: Colors.grey[600], fontSize: 13),
                    ),
                    const SizedBox(height: 24),
                    TextFormField(
                      controller: _orgSlugCtrl,
                      decoration: const InputDecoration(
                        labelText: 'Organization slug',
                        hintText: 'e.g. demo',
                        border: OutlineInputBorder(),
                      ),
                      validator: (v) => v?.isEmpty == true ? 'Required' : null,
                    ),
                    const SizedBox(height: 12),
                    TextFormField(
                      controller: _usernameCtrl,
                      decoration: const InputDecoration(
                        labelText: 'Username',
                        hintText: 'e.g. agent1',
                        border: OutlineInputBorder(),
                      ),
                      validator: (v) => v?.isEmpty == true ? 'Required' : null,
                    ),
                    const SizedBox(height: 12),
                    TextFormField(
                      controller: _passwordCtrl,
                      obscureText: true,
                      decoration: const InputDecoration(
                        labelText: 'Password',
                        border: OutlineInputBorder(),
                      ),
                      validator: (v) => v?.isEmpty == true ? 'Required' : null,
                      onFieldSubmitted: (_) => _login(),
                    ),
                    const SizedBox(height: 12),
                    ExpansionTile(
                      title: const Text('Server connection', style: TextStyle(fontSize: 14)),
                      initiallyExpanded: _showApiSettings,
                      onExpansionChanged: (v) => setState(() => _showApiSettings = v),
                      children: [
                        TextFormField(
                          controller: _apiUrlCtrl,
                          decoration: const InputDecoration(
                            labelText: 'API base URL',
                            hintText: 'http://10.0.2.2:8000/api',
                            border: OutlineInputBorder(),
                            helperText: 'Emulator: 10.0.2.2 · Phone on Wi‑Fi: your PC LAN IP',
                          ),
                        ),
                        const SizedBox(height: 8),
                        Row(
                          children: [
                            Expanded(
                              child: OutlinedButton(
                                onPressed: _testingConnection ? null : _testConnection,
                                child: _testingConnection
                                    ? const SizedBox(
                                        height: 18,
                                        width: 18,
                                        child: CircularProgressIndicator(strokeWidth: 2),
                                      )
                                    : const Text('Test connection'),
                              ),
                            ),
                            const SizedBox(width: 8),
                            TextButton(
                              onPressed: () async {
                                await _apiService.resetBaseUrl();
                                await _initApi();
                                setState(() => _connectionStatus = 'Reset to default URL');
                              },
                              child: const Text('Reset'),
                            ),
                          ],
                        ),
                        if (_connectionStatus.isNotEmpty) ...[
                          const SizedBox(height: 8),
                          Text(
                            _connectionStatus,
                            style: TextStyle(
                              fontSize: 12,
                              color: _connectionStatus.startsWith('Connected')
                                  ? Colors.green[700]
                                  : Colors.orange[800],
                            ),
                          ),
                        ],
                      ],
                    ),
                    const SizedBox(height: 16),
                    if (_isLocked)
                      Container(
                        padding: const EdgeInsets.all(12),
                        decoration: BoxDecoration(color: Colors.orange[50], borderRadius: BorderRadius.circular(8)),
                        child: Text(_lockMessage, style: const TextStyle(color: Colors.orange)),
                      )
                    else if (_error.isNotEmpty)
                      Container(
                        padding: const EdgeInsets.all(12),
                        decoration: BoxDecoration(color: Colors.red[50], borderRadius: BorderRadius.circular(8)),
                        child: Text(_error, style: const TextStyle(color: Colors.red)),
                      ),
                    const SizedBox(height: 16),
                    SizedBox(
                      width: double.infinity,
                      child: ElevatedButton(
                        onPressed: (_loading || _isLocked) ? null : _login,
                        style: ElevatedButton.styleFrom(
                          padding: const EdgeInsets.symmetric(vertical: 14),
                          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)),
                        ),
                        child: _loading
                            ? const SizedBox(height: 20, width: 20, child: CircularProgressIndicator(strokeWidth: 2))
                            : const Text('Sign In'),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
