import path from 'node:path';

import { router } from 'expo-router';
import { fireEvent, renderRouter, screen } from 'expo-router/testing-library';
import * as SecureStore from 'expo-secure-store';

import { ptBR } from '@/i18n/pt-BR';
import { saveDeviceSession } from '@/lib/storage/device-session';
import { saveFamilyProfile } from '@/lib/storage/profile';

import { items } from '../test-utils/secure-store';

jest.mock('expo-secure-store', () => require('../test-utils/secure-store'));

const APP_DIR = path.resolve(__dirname, '../app');

// A tela do idoso consulta a agenda ao abrir.
const schedule = {
  elder: { display_name: 'Maria', timezone: 'America/Sao_Paulo' },
  params: { retry_interval_min: 10, max_device_retries: 2, early_window_min: 180 },
  schedules: [],
  pauses: [],
  answered: [],
};

beforeAll(() => {
  process.env.EXPO_PUBLIC_API_URL = 'http://api.test';
  global.fetch = (async () => ({ ok: true, status: 200, text: async () => JSON.stringify(schedule) })) as unknown as typeof fetch;
});
const session = { deviceId: 'd1', deviceToken: 't1', elder: { id: 'e1', displayName: 'Maria' }, familyNames: ['Ana'] };

beforeEach(() => {
  items.clear();
  jest.clearAllMocks();
});

const open = () => renderRouter(APP_DIR, { initialUrl: '/' });

test('sem nada salvo, abre a escolha de perfil', async () => {
  await open();

  expect(await screen.findByRole('header', { name: ptBR.onboarding.title })).toBeOnTheScreen();
  expect(screen).toHavePathname('/onboarding');
});

test('com o celular conectado, abre a tela do idoso, sem voltar ao início', async () => {
  await saveDeviceSession(session);
  await open();

  expect(await screen.findByText(ptBR.screens.elder)).toBeOnTheScreen();
  expect(screen).toHavePathname('/elder');
  expect(router.canGoBack()).toBe(false);
});

test('com o perfil da família, abre a tela da família', async () => {
  await saveFamilyProfile();
  await open();

  expect(await screen.findByText(ptBR.screens.family)).toBeOnTheScreen();
  expect(screen).toHavePathname('/family');
});

test('celular conectado vale mais que o perfil da família', async () => {
  await saveFamilyProfile();
  await saveDeviceSession(session);
  await open();

  expect(await screen.findByText(ptBR.screens.elder)).toBeOnTheScreen();
});

test('erro de leitura mostra "Tentar de novo", nunca a escolha; a segunda leitura abre o idoso', async () => {
  await saveDeviceSession(session);
  jest.mocked(SecureStore.getItemAsync).mockRejectedValueOnce(new Error('Keystore indisponível'));
  await open();

  const retry = await screen.findByRole('button', { name: ptBR.common.retry });
  expect(screen.getByText(ptBR.errors.unknown)).toBeOnTheScreen();
  expect(screen.queryByText(ptBR.onboarding.title)).toBeNull();
  expect(screen).toHavePathname('/');

  await fireEvent.press(retry);

  expect(await screen.findByText(ptBR.screens.elder)).toBeOnTheScreen();
  expect(screen).toHavePathname('/elder');
});
