// Quem precisar de uma permissão nova acrescenta-a à lista permitida abaixo e à
// tabela do docs/08, no mesmo PR (D33).
import { execFileSync } from 'node:child_process';
import path from 'node:path';

const APP_DIR = path.resolve(__dirname, '..');

const ALLOWED_PERMISSIONS = ['INTERNET', 'VIBRATE'];
const NEVER_ALLOWED_PERMISSIONS = ['REQUEST_IGNORE_BATTERY_OPTIMIZATIONS', 'SYSTEM_ALERT_WINDOW'];

type ManifestEntry = { $: Record<string, string> };

// Lê o manifesto que o `expo prebuild` geraria, sem criar a pasta android/.
function activePermissions(): string[] {
  const stdout = execFileSync(
    process.execPath,
    [require.resolve('expo/bin/cli'), 'config', '--type', 'introspect', '--json'],
    { cwd: APP_DIR, encoding: 'utf8' },
  );
  const manifest = JSON.parse(stdout)._internal.modResults.android.manifest.manifest;
  const entries: ManifestEntry[] = [
    ...(manifest['uses-permission'] ?? []),
    ...(manifest['uses-permission-sdk-23'] ?? []),
  ];
  return entries
    .filter((entry) => entry.$['tools:node'] !== 'remove')
    .map((entry) => entry.$['android:name'].replace('android.permission.', ''))
    .sort();
}

describe('permissões Android do manifesto', () => {
  const active = activePermissions();

  test('só as permissões da lista permitida (docs/08) estão ativas', () => {
    expect(active).toEqual([...ALLOWED_PERMISSIONS].sort());
  });

  test('as proibidas pelas regras 7 e 2 do CLAUDE.md nunca estão ativas', () => {
    for (const forbidden of NEVER_ALLOWED_PERMISSIONS) {
      expect(active).not.toContain(forbidden);
    }
  });
});
