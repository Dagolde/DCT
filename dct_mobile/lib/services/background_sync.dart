import 'package:workmanager/workmanager.dart';
import 'sync_service.dart';

const _syncTaskName = 'dct_background_sync';
const _syncTaskTag = 'dct_sync';

/// Called by WorkManager in a background isolate.
@pragma('vm:entry-point')
void callbackDispatcher() {
  Workmanager().executeTask((task, inputData) async {
    if (task == _syncTaskName) {
      try {
        await SyncService().syncNow();
        return Future.value(true);
      } catch (_) {
        return Future.value(false);
      }
    }
    return Future.value(true);
  });
}

/// Registers periodic background sync with WorkManager.
/// Runs every 15 minutes (minimum interval on Android).
class BackgroundSyncService {
  static Future<void> initialize() async {
    await Workmanager().initialize(callbackDispatcher);
  }

  static Future<void> registerPeriodicSync() async {
    await Workmanager().registerPeriodicTask(
      _syncTaskTag,
      _syncTaskName,
      frequency: const Duration(minutes: 15),
      constraints: Constraints(
        networkType: NetworkType.connected,
        requiresBatteryNotLow: false,
      ),
      existingWorkPolicy: ExistingPeriodicWorkPolicy.keep,
      backoffPolicy: BackoffPolicy.exponential,
      backoffPolicyDelay: const Duration(minutes: 1),
    );
  }

  static Future<void> cancelAll() async {
    await Workmanager().cancelAll();
  }
}
