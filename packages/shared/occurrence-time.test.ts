import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { computeDueAt, localDateOf, nextAlarm, sun0 } from './occurrence-time.ts';

const fixtures = JSON.parse(readFileSync(new URL('./fixtures/occurrence-time.json', import.meta.url), 'utf8'));

for (const c of fixtures.cases) {
  test(`fixture: ${c.name}`, () => {
    assert.equal(computeDueAt(c.local_date, c.local_time, c.tz).toISOString(), new Date(c.expected_utc).toISOString());
  });
}

test('localDateOf usa o fuso do idoso, não o do celular', () => {
  // 02:00Z de 05/12 ainda é 23:00 de 04/12 em São Paulo
  assert.equal(localDateOf(new Date('2026-12-05T02:00:00Z'), 'America/Sao_Paulo'), '2026-12-04');
});

test('localDateOf perto da meia-noite, em São Paulo e em UTC', () => {
  assert.equal(localDateOf(new Date('2026-12-05T02:59:59Z'), 'America/Sao_Paulo'), '2026-12-04');
  assert.equal(localDateOf(new Date('2026-12-05T03:00:00Z'), 'America/Sao_Paulo'), '2026-12-05');
  assert.equal(localDateOf(new Date('2026-12-31T23:59:59Z'), 'UTC'), '2026-12-31');
  assert.equal(localDateOf(new Date('2027-01-01T00:00:00Z'), 'UTC'), '2027-01-01');
});

test('sun0: 2026-12-04 é sexta (5) e 2026-12-06 é domingo (0)', () => {
  assert.equal(sun0('2026-12-04'), 5);
  assert.equal(sun0('2026-12-06'), 0);
});

const daily = {
  id: 's1',
  local_time: '09:00',
  days_of_week: [0, 1, 2, 3, 4, 5, 6],
  valid_from: '2026-12-01',
  valid_until: null,
};

test('nextAlarm: hoje se ainda não passou', () => {
  const next = nextAlarm([daily], 'America/Sao_Paulo', new Date('2026-12-04T11:00:00Z'));
  assert.equal(next?.dueAt.toISOString(), '2026-12-04T12:00:00.000Z');
});

test('nextAlarm: amanhã se hoje já passou', () => {
  const next = nextAlarm([daily], 'America/Sao_Paulo', new Date('2026-12-04T13:00:00Z'));
  assert.equal(next?.dueAt.toISOString(), '2026-12-05T12:00:00.000Z');
});

test('nextAlarm: pula o dia já respondido (resposta antecipada)', () => {
  const next = nextAlarm([daily], 'America/Sao_Paulo', new Date('2026-12-04T11:00:00Z'), {
    answered: [{ schedule_id: 's1', local_date: '2026-12-04' }],
  });
  assert.equal(next?.localDate, '2026-12-05');
});

test('nextAlarm: respeita dias da semana (só segunda a quinta; sexta -> segunda)', () => {
  const weekdays = { ...daily, days_of_week: [1, 2, 3, 4] };
  const next = nextAlarm([weekdays], 'America/Sao_Paulo', new Date('2026-12-04T11:00:00Z'));
  assert.equal(next?.localDate, '2026-12-07');
});

test('nextAlarm: pula folga', () => {
  const next = nextAlarm([daily], 'America/Sao_Paulo', new Date('2026-12-04T11:00:00Z'), {
    pauses: [{ starts_at: '2026-12-04T00:00:00Z', ends_at: '2026-12-05T03:00:00Z' }],
  });
  assert.equal(next?.localDate, '2026-12-05');
});

test('nextAlarm: agenda encerrada não toca', () => {
  const ended = { ...daily, valid_until: '2026-12-03' };
  assert.equal(nextAlarm([ended], 'America/Sao_Paulo', new Date('2026-12-04T11:00:00Z')), null);
});

test('nextAlarm: nova versão começando amanhã substitui a antiga', () => {
  const old = { ...daily, valid_until: '2026-12-04' };
  const fresh = { ...daily, id: 's2', local_time: '10:30', valid_from: '2026-12-05' };
  const next = nextAlarm([old, fresh], 'America/Sao_Paulo', new Date('2026-12-04T13:00:00Z'));
  assert.equal(next?.scheduleId, 's2');
  assert.equal(next?.dueAt.toISOString(), '2026-12-05T13:30:00.000Z');
});
