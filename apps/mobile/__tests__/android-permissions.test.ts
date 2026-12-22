// Quem precisar de uma permissão nova acrescenta-a à lista permitida abaixo e à
// tabela do docs/08, no mesmo PR (D33).
import { execFileSync } from 'node:child_process';
import path from 'node:path';

const APP_DIR = path.resolve(__dirname, '..');

const ALLOWED_PERMISSIONS = ['INTERNET', 'VIBRATE'];
const NEVER_ALLOWED_PERMISSIONS = ['REQUEST_IGNORE_BATTERY_OPTIMIZATIONS', 'SYSTEM_ALERT_WINDOW'];

type ManifestEntry = { $: Record<string, string> };

// Lê o manifesto que o `expo prebuild` geraria, sem criar a pasta android/.
function readManifest() {
  const stdout = execFileSync(
    process.execPath,
    [require.resolve('expo/bin/cli'), 'config', '--type', 'introspect', '--json'],
    { cwd: APP_DIR, encoding: 'utf8' },
  );
  return JSON.parse(stdout)._internal.modResults.android.manifest.manifest;
}

type Manifest = ReturnType<typeof readManifest>;

function permissionEntries(manifest: Manifest): ManifestEntry[] {
  return [...(manifest['uses-permission'] ?? []), ...(manifest['uses-permission-sdk-23'] ?? [])];
}

const shortName = (entry: ManifestEntry) => entry.$['android:name'].replace('android.permission.', '');

describe('permissões Android do manifesto', () => {
  const manifest = readManifest();
  const active = permissionEntries(manifest)
    .filter((entry) => entry.$['tools:node'] !== 'remove')
    .map(shortName)
    .sort();

  test('só as permissões da lista permitida (docs/08) estão ativas', () => {
    expect(active).toEqual([...ALLOWED_PERMISSIONS].sort());
  });

  test('as proibidas pelas regras 7 e 2 do CLAUDE.md nunca estão ativas', () => {
    for (const forbidden of NEVER_ALLOWED_PERMISSIONS) {
      expect(active).not.toContain(forbidden);
    }
  });

  // As bibliotecas trazem permissões no manifesto delas, que o introspect não mostra. O
  // androidx.biometric (via expo-secure-store) traz estas duas; só o `remove` as tira do build.
  test('as permissões de biometria do androidx.biometric estão marcadas para remoção', () => {
    const removed = permissionEntries(manifest)
      .filter((entry) => entry.$['tools:node'] === 'remove')
      .map(shortName);

    expect(removed).toEqual(expect.arrayContaining(['USE_BIOMETRIC', 'USE_FINGERPRINT']));
  });

  test('o SecureStore fica fora do backup do Android (D34)', () => {
    const application = manifest.application[0].$;

    expect(application['android:fullBackupContent']).toBe('@xml/secure_store_backup_rules');
    expect(application['android:dataExtractionRules']).toBe('@xml/secure_store_data_extraction_rules');
  });
});
