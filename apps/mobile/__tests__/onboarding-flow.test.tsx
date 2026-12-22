import path from 'node:path';

import { router } from 'expo-router';
import { act, fireEvent, renderRouter, screen } from 'expo-router/testing-library';
import Constants from 'expo-constants';
import * as SecureStore from 'expo-secure-store';
import { BackHandler, Platform } from 'react-native';

import { ptBR } from '@/i18n/pt-BR';
import { loadDeviceSession } from '@/lib/storage/device-session';
import { isFamilyProfile, saveFamilyProfile } from '@/lib/storage/profile';

import { items } from '../test-utils/secure-store';

jest.mock('expo-secure-store', () => require('../test-utils/secure-store'));

const APP_DIR = path.resolve(__dirname, '../app');

const paired = {
  device_id: 'd1',
  device_token: 't1',
  elder: { id: 'e1', display_name: 'Maria' },
  family_names: ['Ana', 'João'],
  consent_required: true,
  terms_version: '2026-12-01',
};

const schedule = {
  elder: { display_name: 'Maria', timezone: 'America/Sao_Paulo' },
  params: { retry_interval_min: 10, max_device_retries: 2, early_window_min: 180 },
  schedules: [],
  pauses: [],
  answered: [],
};

const reply = (status: number, body: unknown) => ({
  ok: status < 300,
  status,
  text: async () => JSON.stringify(body),
});

let fetchMock: jest.Mock;

beforeAll(() => {
  process.env.EXPO_PUBLIC_API_URL = 'http://api.test';
});

beforeEach(() => {
  items.clear();
  jest.clearAllMocks();
  // Depois de conectar, a tela do idoso consulta a agenda.
  fetchMock = jest.fn(async (url: string) => reply(200, url.endsWith('/schedule') ? schedule : paired));
  global.fetch = fetchMock as unknown as typeof fetch;
});

const button = (name: string) => screen.getByRole('button', { name });
const field = () => screen.getByLabelText(ptBR.pairing.codeLabel);

async function openCodeScreen() {
  await renderRouter(APP_DIR, { initialUrl: '/onboarding' });
  await fireEvent.press(button(ptBR.onboarding.elder));
  expect(screen).toHavePathname('/onboarding/code');
}

async function typeAndConnect(code = '482913') {
  await fireEvent.changeText(field(), code);
  await fireEvent.press(button(ptBR.pairing.connect));
}

describe('escolha de perfil', () => {
  test('"Sou o familiar" grava o perfil e vai para a família sem poder voltar', async () => {
    await renderRouter(APP_DIR, { initialUrl: '/onboarding' });

    await fireEvent.press(button(ptBR.onboarding.family));

    expect(screen).toHavePathname('/family');
    await expect(isFamilyProfile()).resolves.toBe(true);
    expect(router.canGoBack()).toBe(false);
  });

  test('o idoso vai para o código e nada é gravado; "Voltar" retorna à escolha', async () => {
    await openCodeScreen();

    expect(items.size).toBe(0);
    await fireEvent.press(button(ptBR.pairing.back));
    expect(screen).toHavePathname('/onboarding');
  });

  test('dois toques na escolha abrem uma só tela de código: um "Voltar" basta', async () => {
    await renderRouter(APP_DIR, { initialUrl: '/onboarding' });
    const choose = button(ptBR.onboarding.elder);

    await act(async () => {
      choose.props.onClick?.({ persist: () => {} });
      choose.props.onClick?.({ persist: () => {} });
    });
    await fireEvent.press(button(ptBR.pairing.back));

    expect(screen).toHavePathname('/onboarding');
  });

  test('se a gravação do perfil falhar, mostra o erro e fica na tela', async () => {
    jest.mocked(SecureStore.setItemAsync).mockRejectedValueOnce(new Error('falhou'));
    await renderRouter(APP_DIR, { initialUrl: '/onboarding' });

    await fireEvent.press(button(ptBR.onboarding.family));

    expect(screen.getByText(ptBR.errors.unknown)).toBeOnTheScreen();
    expect(screen).toHavePathname('/onboarding');
  });

  test('"Voltar à escolha" apaga o perfil da família', async () => {
    await saveFamilyProfile();
    await renderRouter(APP_DIR, { initialUrl: '/family' });

    await fireEvent.press(button(ptBR.family.backToChoice));

    expect(screen).toHavePathname('/onboarding');
    await expect(isFamilyProfile()).resolves.toBe(false);
  });
});

describe('conexão por código', () => {
  test('"Conectar" só fica ativo com 6 números, e nada é enviado sozinho', async () => {
    await openCodeScreen();

    await fireEvent.changeText(field(), '48291');
    expect(button(ptBR.pairing.connect)).toBeDisabled();

    await fireEvent.changeText(field(), '482913');
    expect(button(ptBR.pairing.connect)).toBeEnabled();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  test('colar "482 913" (ou mais) deixa 6 números', async () => {
    await openCodeScreen();

    await fireEvent.changeText(field(), 'a482 913 7');

    expect(field().props.value).toBe('482913');
  });

  test('envia o código, grava a sessão com os nomes e chega ao idoso sem poder voltar', async () => {
    await saveFamilyProfile();
    // O Jest não traz os dados do aparelho nem a versão do app.
    Constants.expoConfig!.version = '0.1.0';
    const constants = jest.spyOn(Platform, 'constants', 'get');
    constants.mockReturnValue({ Model: 'M'.repeat(100), Release: '14' } as unknown as typeof Platform.constants);
    await openCodeScreen();

    await typeAndConnect();

    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe('http://api.test/v1/device/pair');
    expect(JSON.parse(init.body)).toEqual({
      code: '482913',
      platform: 'android',
      model: 'M'.repeat(80),
      os_version: '14',
      app_version: '0.1.0',
    });
    await expect(loadDeviceSession()).resolves.toEqual({
      deviceId: 'd1',
      deviceToken: 't1',
      elder: { id: 'e1', displayName: 'Maria' },
      familyNames: ['Ana', 'João'],
    });
    await expect(isFamilyProfile()).resolves.toBe(false);
    expect(screen).toHavePathname('/elder');
    expect(router.canGoBack()).toBe(false);
    constants.mockRestore();
  });

  test('dois toques seguidos fazem um só pedido, com o botão ocupado', async () => {
    let finish: (value: unknown) => void = () => {};
    fetchMock.mockImplementation(() => new Promise((resolve) => (finish = resolve)));
    await openCodeScreen();
    await fireEvent.changeText(field(), '482913');

    const connect = button(ptBR.pairing.connect);
    await act(async () => {
      // Os dois toques no mesmo ciclo, antes de a tela se redesenhar.
      connect.props.onClick?.({ persist: () => {} });
      connect.props.onClick?.({ persist: () => {} });
    });

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(button(ptBR.pairing.connecting)).toBeBusy();
    expect(button(ptBR.pairing.connecting)).toBeDisabled();
    await act(async () => finish(reply(200, paired)));
    expect(screen).toHavePathname('/elder');
  });

  test.each([
    ['pairing_code_used', ''],
    ['pairing_code_expired', ''],
    ['pairing_code_invalid', '482913'],
  ] as const)('%s mostra o texto e deixa o campo como "%s"', async (code, left) => {
    fetchMock.mockResolvedValue(reply(400, { error: { code, message: 'x' } }));
    await openCodeScreen();

    await typeAndConnect();

    expect(screen.getByText(ptBR.errors[code])).toBeOnTheScreen();
    expect(field().props.value).toBe(left);
  });

  test('sem rede, mantém o código; digitar de novo apaga o erro', async () => {
    fetchMock.mockRejectedValue(new TypeError('Network request failed'));
    await openCodeScreen();

    await typeAndConnect();

    expect(screen.getByText(ptBR.errors.network)).toBeOnTheScreen();
    expect(field().props.value).toBe('482913');
    await fireEvent.changeText(field(), '48291');
    expect(screen.queryByText(ptBR.errors.network)).toBeNull();
  });

  test('falha ao gravar: "Tentar de novo" grava sem pedir o código outra vez', async () => {
    jest.mocked(SecureStore.setItemAsync).mockRejectedValueOnce(new Error('falhou'));
    const listen = jest.spyOn(BackHandler, 'addEventListener');
    await openCodeScreen();

    await typeAndConnect();

    expect(screen.getByText(ptBR.errors.unknown)).toBeOnTheScreen();
    expect(field().props.editable).toBe(false);
    expect(screen.queryByRole('button', { name: ptBR.pairing.back })).toBeNull();
    // O voltar do Android fica retido enquanto a conexão não foi gravada.
    expect(listen).toHaveBeenCalledWith('hardwareBackPress', expect.any(Function));

    await fireEvent.press(button(ptBR.common.retry));

    // Um só pareamento; o outro pedido é a tela do idoso consultando a agenda.
    expect(fetchMock.mock.calls.filter(([url]) => url.endsWith('/pair'))).toHaveLength(1);
    expect(screen).toHavePathname('/elder');
    await expect(loadDeviceSession()).resolves.toMatchObject({ deviceToken: 't1' });
    listen.mockRestore();
  });
});
