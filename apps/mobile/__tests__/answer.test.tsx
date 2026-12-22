import path from 'node:path';

import { router } from 'expo-router';
import { act, fireEvent, renderRouter, screen } from 'expo-router/testing-library';
import { Linking } from 'react-native';

import { ptBR } from '@/i18n/pt-BR';
import { saveDeviceSession } from '@/lib/storage/device-session';
import { saveFamilyContacts } from '@/lib/storage/family-contacts';

import { press as holdPress, send } from '../test-utils/hold';
import { schedule } from '../test-utils/schedule';
import { items } from '../test-utils/secure-store';

jest.mock('expo-secure-store', () => require('../test-utils/secure-store'));
jest.mock('expo-crypto', () => require('../test-utils/expo-crypto'));
jest.mock('expo-haptics', () => require('../test-utils/expo-haptics'));

const APP_DIR = path.resolve(__dirname, '../app');
const URL = '/elder/answer?schedule=s1&date=2026-12-22';
const session = { deviceId: 'd1', deviceToken: 't1', elder: { id: 'e1', displayName: 'Maria' }, familyNames: ['Ana'] };
const contacts = [
  { name: 'Ana', phone: '+55 (11) 98888-0000', receivesAlerts: true },
  { name: 'João', phone: null, receivesAlerts: true },
  { name: 'Rita', phone: '11 97777-0000', receivesAlerts: false },
];

type Reply = 'ok' | 'offline' | 'pending' | 'revoked';
let reply: Reply;
let answered: boolean;
let fetchMock: jest.Mock;
let finish: () => void;
let openURL: jest.SpyInstance;

const response = (status: number, body: unknown) => ({ ok: status < 300, status, text: async () => JSON.stringify(body) });

beforeAll(() => {
  process.env.EXPO_PUBLIC_API_URL = 'http://api.test';
});

beforeEach(async () => {
  jest.useFakeTimers({ now: new Date('2026-12-22T15:00:00Z') });
  items.clear();
  jest.clearAllMocks();
  await saveDeviceSession(session);
  await saveFamilyContacts(contacts);
  reply = 'ok';
  answered = false;
  openURL = jest.spyOn(Linking, 'openURL').mockResolvedValue(undefined);
  fetchMock = jest.fn(async (url: string) => {
    if (url.endsWith('/schedule')) {
      const done = answered ? [{ schedule_id: 's1', local_date: '2026-12-22', status: 'answered_ok' }] : [];
      return response(200, { ...schedule, answered: done, family: [] });
    }
    if (reply === 'offline') throw new TypeError('Network request failed');
    if (reply === 'revoked') return response(401, { error: { code: 'device_revoked', message: 'x' } });
    if (reply === 'pending') {
      return new Promise((resolve) => (finish = () => resolve(response(200, {}))));
    }
    answered = true;
    return response(200, {});
  });
  global.fetch = fetchMock as unknown as typeof fetch;
});
afterEach(() => jest.useRealTimers());

const button = (name: string) => screen.getByRole('button', { name });
const tap = (name: string) => fireEvent.press(button(name));
const queryButton = (name: string) => screen.queryByRole('button', { name });
const answers = () =>
  fetchMock.mock.calls.filter(([url]) => url.endsWith('/answers')).map(([, init]) => JSON.parse(init.body));
const wait = (ms: number) => act(async () => void (await jest.advanceTimersByTimeAsync(ms)));

async function hold(name: string, ms = 1000) {
  await holdPress(button(name));
  await wait(ms);
}

async function answerWith(name: string) {
  await renderRouter(APP_DIR, { initialUrl: URL });
  await screen.findByRole('header', { name: 'Bom dia, Maria! ☀️' });
  await hold(name);
}

async function doubleTap(name: string) {
  const target = button(name);
  await act(async () => {
    target.props.onClick?.({ persist: () => {} });
    target.props.onClick?.({ persist: () => {} });
  });
}

describe('tela de resposta', () => {
  test.each([
    [ptBR.checkin.ok, 'ok'],
    [ptBR.checkin.not_ok, 'not_ok'],
  ])('segurar "%s" manda %s, com a agenda e a data do endereço', async (name, answer) => {
    await answerWith(name);

    expect(answers()).toEqual([
      expect.objectContaining({ answer, schedule_id: 's1', local_date: '2026-12-22', source: 'app', attempt: 1 }),
    ]);
  });

  test('soltar antes não manda nada', async () => {
    await renderRouter(APP_DIR, { initialUrl: URL });
    await screen.findByRole('header', { name: 'Bom dia, Maria! ☀️' });
    await hold(ptBR.checkin.ok, 500);
    await send(button(ptBR.checkin.ok), 'onResponderRelease');
    await wait(2000);

    expect(answers()).toEqual([]);
  });

  test.each(['', '?schedule=s1', '?schedule=s1&date=hoje'])('parâmetros "%s" levam à tela do idoso', async (query) => {
    await renderRouter(APP_DIR, { initialUrl: `/elder/answer${query}` });

    expect(await screen.findByText(ptBR.screens.elder)).toBeOnTheScreen();
    expect(screen).toHavePathname('/elder');
  });

  test('sem sessão, volta ao início', async () => {
    items.clear();

    await renderRouter(APP_DIR, { initialUrl: URL });

    expect(await screen.findByRole('header', { name: ptBR.onboarding.title })).toBeOnTheScreen();
  });
});

describe('depois do 👍', () => {
  test('enviando e enviado; "Pronto" volta à tela do idoso, sem o botão', async () => {
    reply = 'pending';
    await answerWith(ptBR.checkin.ok);
    expect(screen.getByText(ptBR.afterOk.sending)).toBeOnTheScreen();
    expect(screen.queryByText(ptBR.afterOk.sent)).toBeNull();

    answered = true;
    await act(async () => finish());
    expect(screen.getByText(ptBR.afterOk.sent)).toBeOnTheScreen();
    await tap(ptBR.afterOk.done);

    expect(await screen.findByText(ptBR.screens.elder)).toBeOnTheScreen();
    expect(queryButton(ptBR.elder.goodMorning)).toBeNull();
    expect(router.canGoBack()).toBe(false);
  });

  test('"Tentar de novo" reenvia o mesmo evento, um pedido por vez', async () => {
    reply = 'offline';
    await answerWith(ptBR.checkin.ok);
    expect(screen.getByText(ptBR.afterOk.failed)).toBeOnTheScreen();
    expect(screen.getByText(ptBR.errors.network)).toBeOnTheScreen();
    expect(queryButton(ptBR.afterOk.done)).toBeNull();

    await wait(60_000);
    reply = 'pending';
    await doubleTap(ptBR.common.retry);
    await act(async () => finish());

    const [first, second] = answers();
    expect(answers()).toHaveLength(2);
    expect(second.client_event_id).toBe(first.client_event_id);
    expect(second.answered_at).toBe(first.answered_at);
    expect(screen.getByText(ptBR.afterOk.sent)).toBeOnTheScreen();
  });

  test('celular desconectado vai para a tela própria, sem voltar', async () => {
    reply = 'revoked';

    await answerWith(ptBR.checkin.ok);

    expect(screen).toHavePathname('/elder/disconnected');
    expect(router.canGoBack()).toBe(false);
  });
});

describe('depois do 👎', () => {
  test('os telefones aparecem com o envio ainda pendente', async () => {
    reply = 'pending';

    await answerWith(ptBR.checkin.not_ok);

    expect(screen.getByText(ptBR.afterNotOk.sending)).toBeOnTheScreen();
    expect(button('Ligar para Ana')).toBeEnabled();
    expect(button('Ligar para Rita')).toBeEnabled();
    expect(queryButton('Ligar para João')).toBeNull();
    expect(button(ptBR.afterNotOk.samu)).toBeEnabled();
    expect(queryButton(ptBR.afterNotOk.close)).toBeNull();
  });

  test('enviado cita só quem recebe alertas, e "Fechar" volta à tela do idoso', async () => {
    await answerWith(ptBR.checkin.not_ok);

    expect(screen.getByText('Avisamos Ana e João.')).toBeOnTheScreen();
    await tap(ptBR.afterNotOk.close);

    expect(await screen.findByText(ptBR.screens.elder)).toBeOnTheScreen();
    expect(router.canGoBack()).toBe(false);
  });

  test.each(['offline', 'revoked'] as const)('com "%s", fica na tela com os telefones', async (failure) => {
    reply = failure;

    await answerWith(ptBR.checkin.not_ok);

    expect(screen.getByText(ptBR.afterNotOk.failed)).toBeOnTheScreen();
    expect(screen).toHavePathname('/elder/answer');
    expect(button('Ligar para Ana')).toBeEnabled();
    expect(button(ptBR.afterNotOk.samu)).toBeEnabled();
    expect(queryButton(ptBR.afterNotOk.close)).toBeNull();
    expect(screen.queryByText(/Avisamos/)).toBeNull();

    reply = 'ok';
    await tap(ptBR.common.retry);
    expect(screen.getByText('Avisamos Ana e João.')).toBeOnTheScreen();
    expect(answers()[1].client_event_id).toBe(answers()[0].client_event_id);
  });

  test('sem contatos guardados, só o 192', async () => {
    items.delete('tobem.familyContacts');

    await answerWith(ptBR.checkin.not_ok);

    expect(screen.getByText(ptBR.afterNotOk.sentFamily)).toBeOnTheScreen();
    expect(screen.queryByRole('button', { name: /Ligar para/ })).toBeNull();
    expect(button(ptBR.afterNotOk.samu)).toBeEnabled();
  });

  test('no máximo três telefones', async () => {
    await saveFamilyContacts(['A', 'B', 'C', 'D'].map((name) => ({ name, phone: '1', receivesAlerts: true })));

    await answerWith(ptBR.checkin.not_ok);

    expect(screen.getAllByRole('button', { name: /Ligar para/ })).toHaveLength(3);
  });

  test('ligar abre o discador com o número limpo; se não abrir, mostra o número', async () => {
    await answerWith(ptBR.checkin.not_ok);

    await tap('Ligar para Ana');
    expect(openURL).toHaveBeenLastCalledWith('tel:+5511988880000');
    openURL.mockRejectedValueOnce(new Error('sem discador'));
    await tap(ptBR.afterNotOk.samu);

    expect(openURL).toHaveBeenLastCalledWith('tel:192');
    expect(screen.getByRole('header', { name: '192' })).toBeOnTheScreen();
  });
});

test('caminho inteiro: "Dar bom dia", segurar 👍, "Pronto" e o botão some', async () => {
  await renderRouter(APP_DIR, { initialUrl: '/elder' });
  await fireEvent.press(await screen.findByRole('button', { name: ptBR.elder.goodMorning }));
  await screen.findByRole('header', { name: 'Bom dia, Maria! ☀️' });

  await hold(ptBR.checkin.ok);
  await tap(ptBR.afterOk.done);

  expect(await screen.findByText(ptBR.screens.elder)).toBeOnTheScreen();
  expect(queryButton(ptBR.elder.goodMorning)).toBeNull();
});

test('voltar da resposta sem responder consulta a agenda de novo', async () => {
  await renderRouter(APP_DIR, { initialUrl: '/elder' });
  await fireEvent.press(await screen.findByRole('button', { name: ptBR.elder.goodMorning }));
  await screen.findByRole('header', { name: 'Bom dia, Maria! ☀️' });
  answered = true;

  await act(async () => router.back());

  expect(await screen.findByText(ptBR.screens.elder)).toBeOnTheScreen();
  expect(queryButton(ptBR.elder.goodMorning)).toBeNull();
});
