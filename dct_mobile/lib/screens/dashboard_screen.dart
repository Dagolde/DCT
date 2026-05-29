import 'package:flutter/material.dart';
import '../services/api_service.dart';
import 'login_screen.dart';
import 'forms_screen.dart';
import 'submitted_forms_screen.dart';
import 'report_issue_screen.dart';

class DashboardScreen extends StatefulWidget {
  const DashboardScreen({super.key});

  @override
  State<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends State<DashboardScreen> {
  int _selectedIndex = 0;

  final List<Widget> _screens = const [
    FormsScreen(),
    SubmittedFormsScreen(),
    ReportIssueScreen(),
  ];

  Future<void> _logout() async {
    final api = ApiService();
    await api.ensureInitialized();
    try {
      final refresh = await api.readRefreshToken();
      if (refresh != null) {
        await api.dio.post('/auth/logout/', data: {'refresh': refresh});
      }
    } catch (_) {}
    await api.clearTokens();
    if (mounted) {
      Navigator.of(context).pushReplacement(
        MaterialPageRoute(builder: (_) => const LoginScreen()),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('DCT Agent'),
        actions: [
          IconButton(icon: const Icon(Icons.logout), onPressed: _logout, tooltip: 'Logout'),
        ],
      ),
      body: _screens[_selectedIndex],
      bottomNavigationBar: BottomNavigationBar(
        currentIndex: _selectedIndex,
        onTap: (i) => setState(() => _selectedIndex = i),
        items: const [
          BottomNavigationBarItem(icon: Icon(Icons.assignment), label: 'New Forms'),
          BottomNavigationBarItem(icon: Icon(Icons.check_circle), label: 'Submitted'),
          BottomNavigationBarItem(icon: Icon(Icons.report_problem), label: 'Report Issue'),
        ],
      ),
    );
  }
}
