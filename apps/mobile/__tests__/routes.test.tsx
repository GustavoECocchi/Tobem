import path from 'node:path';

import { renderRouter, screen } from 'expo-router/testing-library';

import { ptBR } from '@/i18n/pt-BR';

const APP_DIR = path.resolve(__dirname, '../app');

// D32: cada perfil tem seu caminho (pastas comuns, não grupos).
test('/elder tem pathname /elder e mostra a tela do idoso', async () => {
  await renderRouter(APP_DIR, { initialUrl: '/elder' });

  expect(screen).toHavePathname('/elder');
  expect(screen.getByText(ptBR.screens.elder)).toBeOnTheScreen();
});

test('/family tem pathname /family e mostra a tela da família', async () => {
  await renderRouter(APP_DIR, { initialUrl: '/family' });

  expect(screen).toHavePathname('/family');
  expect(screen.getByText(ptBR.screens.family)).toBeOnTheScreen();
});
