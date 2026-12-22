import * as SecureStore from 'expo-secure-store';

import { clearDeviceSession, loadDeviceSession, saveDeviceSession } from '@/lib/storage/device-session';

jest.mock('expo-secure-store', () => {
  const items = new Map<string, string>();
  return {
    getItemAsync: jest.fn(async (key: string) => items.get(key) ?? null),
    setItemAsync: jest.fn(async (key: string, value: string) => void items.set(key, value)),
    deleteItemAsync: jest.fn(async (key: string) => void items.delete(key)),
  };
});

const session = {
  deviceId: 'd1',
  deviceToken: 't1',
  elder: { id: 'e1', displayName: 'Maria' },
  familyNames: ['Ana', 'João'],
};

beforeEach(async () => {
  await clearDeviceSession();
  jest.clearAllMocks();
});

test('salva numa única chave, lê de volta e apaga', async () => {
  await expect(loadDeviceSession()).resolves.toBeNull();

  await saveDeviceSession(session);

  expect(SecureStore.setItemAsync).toHaveBeenCalledTimes(1);
  await expect(loadDeviceSession()).resolves.toEqual(session);

  await clearDeviceSession();

  await expect(loadDeviceSession()).resolves.toBeNull();
});

test.each([
  ['JSON quebrado', '{"deviceId":'],
  ['não é objeto', 'null'],
  ['sem token', JSON.stringify({ ...session, deviceToken: undefined })],
  ['token vazio', JSON.stringify({ ...session, deviceToken: '' })],
  ['sem idoso', JSON.stringify({ deviceId: 'd1', deviceToken: 't1' })],
  ['idoso sem nome', JSON.stringify({ ...session, elder: { id: 'e1' } })],
  ['sem nomes da família', JSON.stringify({ ...session, familyNames: undefined })],
  ['nome da família vazio', JSON.stringify({ ...session, familyNames: ['Ana', ''] })],
  ['nome da família que não é texto', JSON.stringify({ ...session, familyNames: ['Ana', 2] })],
])('conteúdo inválido (%s) conta como sem sessão', async (_, raw) => {
  jest.mocked(SecureStore.getItemAsync).mockResolvedValueOnce(raw);

  await expect(loadDeviceSession()).resolves.toBeNull();
});

test('erro do SecureStore sobe e nada é apagado', async () => {
  await saveDeviceSession(session);
  jest.mocked(SecureStore.getItemAsync).mockRejectedValueOnce(new Error('Keystore indisponível'));

  await expect(loadDeviceSession()).rejects.toThrow('Keystore indisponível');

  expect(SecureStore.deleteItemAsync).not.toHaveBeenCalled();
  await expect(loadDeviceSession()).resolves.toEqual(session);
});
