import path from 'node:path';

import { renderRouter, screen } from 'expo-router/testing-library';

import { ptBR } from '@/i18n/pt-BR';

import { schedule } from '../test-utils/schedule';
import { items } from '../test-utils/secure-store';

jest.mock('expo-secure-store', () => require('../test-utils/secure-store'));

const APP_DIR = path.resolve(__dirname, '../app');

// A tela do idoso consulta a agenda ao abrir.
beforeAll(() => {
  process.env.EXPO_PUBLIC_API_URL = 'http://api.test';
  global.fetch = (async () => ({ ok: true, status: 200, text: async () => JSON.stringify(schedule) })) as unknown as typeof fetch;
});

// D32: cada perfil tem seu caminho (pastas comuns, não grupos).
beforeEach(() => {
  items.set(
    'tobem.deviceSession',
    JSON.stringify({ deviceId: 'd1', deviceToken: 't1', elder: { id: 'e1', displayName: 'Maria' }, familyNames: [] }),
  );
});

test('/elder tem pathname /elder e mostra a tela do idoso', async () => {
  await renderRouter(APP_DIR, { initialUrl: '/elder' });

  expect(await screen.findByText(ptBR.screens.elder)).toBeOnTheScreen();
  expect(screen).toHavePathname('/elder');
});

test('/family tem pathname /family e mostra a tela da família', async () => {
  await renderRouter(APP_DIR, { initialUrl: '/family' });

  expect(screen).toHavePathname('/family');
  expect(screen.getByText(ptBR.screens.family)).toBeOnTheScreen();
});
