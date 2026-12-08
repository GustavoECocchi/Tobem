import path from 'node:path';

import { renderRouter, screen } from 'expo-router/testing-library';

import { ptBR } from '@/i18n/pt-BR';

test('abrir o app em / leva ao onboarding, que mostra o título do pt-BR', async () => {
  await renderRouter(path.resolve(__dirname, '../app'), { initialUrl: '/' });

  expect(screen).toHavePathname('/onboarding');
  expect(screen.getByText(ptBR.screens.onboarding)).toBeOnTheScreen();
});
