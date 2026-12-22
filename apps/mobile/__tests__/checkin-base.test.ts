import { Linking } from 'react-native';

import { pendingToday } from '@/features/checkin/today';
import type { DeviceSchedule, Schedule } from '@/lib/api/device';
import { call } from '@/lib/call';
import { clearDeviceSession, loadDeviceSession, saveDeviceSession } from '@/lib/storage/device-session';
import { loadFamilyContacts, saveFamilyContacts } from '@/lib/storage/family-contacts';

import * as SecureStore from '../test-utils/secure-store';

jest.mock('expo-secure-store', () => require('../test-utils/secure-store'));

const version: Schedule = {
  id: 's1',
  kind: 'checkin',
  title: 'Bom dia',
  localTime: '07:00',
  daysOfWeek: [0, 1, 2, 3, 4, 5, 6],
  validFrom: '2026-12-01',
  validUntil: null,
};
const data = (over: Partial<DeviceSchedule> = {}): DeviceSchedule => ({
  elder: { displayName: 'Maria', timezone: 'America/Sao_Paulo' },
  params: { retryIntervalMin: 10, maxDeviceRetries: 2, earlyWindowMin: 180 },
  schedules: [version],
  pauses: [],
  answered: [],
  family: [],
  ...over,
});
const noon = new Date('2026-12-22T15:00:00Z'); // terça, 12:00 em São Paulo
const today = { scheduleId: 's1', localDate: '2026-12-22' };

describe('pendingToday', () => {
  test('devolve a versão de hoje, não a de amanhã', () => {
    const old = { ...version, validUntil: '2026-12-22' };
    const next = { ...version, id: 's2', validFrom: '2026-12-23' };

    expect(pendingToday(data({ schedules: [next, old] }), noon)).toEqual(today);
  });

  test.each([
    ['dia fora da agenda', { schedules: [{ ...version, daysOfWeek: [0] }] }],
    ['folga agora', { pauses: [{ id: 'p', startsAt: '2026-12-22T00:00:00Z', endsAt: '2026-12-23T00:00:00Z' }] }],
    ['já respondido', { answered: [{ ...today, status: 'answered_ok' as const }] }],
    ['só começa amanhã', { schedules: [{ ...version, validFrom: '2026-12-23' }] }],
  ])('%s: nada pendente', (_name, over) => {
    expect(pendingToday(data(over), noon)).toBeNull();
  });

  test('folga que já acabou não conta', () => {
    const pauses = [{ id: 'p', startsAt: '2026-12-20T00:00:00Z', endsAt: '2026-12-21T00:00:00Z' }];
    expect(pendingToday(data({ pauses }), noon)).toEqual(today);
  });

  test('o dia é o do idoso, não o de UTC', () => {
    const late = new Date('2026-12-23T01:00:00Z'); // ainda 22:00 do dia 22 em São Paulo
    expect(pendingToday(data(), late)).toEqual(today);
  });
});

const contacts = [{ name: 'Ana', phone: '+55 11 9', receivesAlerts: true }];
const session = { deviceId: 'd', deviceToken: 't', elder: { id: 'e', displayName: 'Maria' }, familyNames: [] };

describe('contatos da família', () => {
  beforeEach(() => {
    SecureStore.items.clear();
    jest.clearAllMocks();
  });

  test('gravam e leem', async () => {
    await saveFamilyContacts(contacts);
    await expect(loadFamilyContacts()).resolves.toEqual(contacts);
  });

  test.each(['{', '{}', '[{"name":1}]'])('conteúdo %s vira lista vazia', async (raw) => {
    SecureStore.items.set('tobem.familyContacts', raw);
    await expect(loadFamilyContacts()).resolves.toEqual([]);
  });

  test('são apagados junto com a sessão', async () => {
    await saveDeviceSession(session);
    await saveFamilyContacts(contacts);

    await clearDeviceSession();

    await expect(loadFamilyContacts()).resolves.toEqual([]);
  });

  test('falha ao apagá-los não impede de desconectar', async () => {
    await saveDeviceSession(session);
    jest
      .mocked(SecureStore.deleteItemAsync)
      .mockImplementationOnce(async (key) => void SecureStore.items.delete(key))
      .mockRejectedValueOnce(new Error('falhou'));

    await expect(clearDeviceSession()).resolves.toBeUndefined();
    await expect(loadDeviceSession()).resolves.toBeNull();
  });
});

test('call abre o discador só com os números e o + inicial', async () => {
  const open = jest.spyOn(Linking, 'openURL').mockResolvedValue(undefined);

  await call(' +55 (11) 98888-0000 ');
  await call('192');

  expect(open.mock.calls).toEqual([['tel:+5511988880000'], ['tel:192']]);
});
