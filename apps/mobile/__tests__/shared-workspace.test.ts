import { readFileSync } from 'node:fs';
import path from 'node:path';

import { computeDueAt } from '@tobem/shared/occurrence-time';

// O app usa a função de horário do packages/shared sem copiá-la (D25). Este teste prova que
// o workspace resolve dentro do Jest e que o .ts do shared é transformado.
test('computeDueAt do shared acerta o primeiro caso do fixture, lido do arquivo', () => {
  const sharedDir = path.dirname(require.resolve('@tobem/shared/occurrence-time'));
  const fixtures = JSON.parse(readFileSync(path.join(sharedDir, 'fixtures', 'occurrence-time.json'), 'utf8'));
  const first = fixtures.cases[0];

  const due = computeDueAt(first.local_date, first.local_time, first.tz);

  expect(due.toISOString()).toBe(new Date(first.expected_utc).toISOString());
});
