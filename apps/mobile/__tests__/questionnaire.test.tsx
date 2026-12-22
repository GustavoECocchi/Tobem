import path from 'node:path';

import { router } from 'expo-router';
import { act, fireEvent, renderRouter, screen } from 'expo-router/testing-library';
import { BackHandler } from 'react-native';

import { ptBR } from '@/i18n/pt-BR';
import { loadDeviceSession, saveDeviceSession } from '@/lib/storage/device-session';

import { emptySchedule, schedule } from '../test-utils/schedule';
import { items } from '../test-utils/secure-store';

jest.mock('expo-secure-store', () => require('../test-utils/secure-store'));
jest.mock('expo-crypto', () => require('../test-utils/expo-crypto'));

const APP_DIR = path.resolve(__dirname, '../app');
const session = { deviceId: 'd1', deviceToken: 't1', elder: { id: 'e1', displayName: 'Maria' }, familyNames: ['Ana'] };
const saved = (todayTime: string | null) => ({
  status: 200,
  body: { id: 's1', local_time: '07:00', days_of_week: [0], valid_from: '2026-12-22', changed: true, today_time: todayTime },
});

type Reply = { status: number; body?: unknown } | 'offline' | 'pending';
const fail = (status: number, code: string): Reply => ({ status, body: { error: { code, message: 'x' } } });

// Uma resposta por rota; o teste troca o que precisar.
let replies: Record<string, Reply>;
let fetchMock: jest.Mock;
let finish: (reply: Reply) => void;

function respond(reply: Exclude<Reply, string>) {
  const text = reply.body === undefined ? '' : JSON.stringify(reply.body);
  return { ok: reply.status < 300, status: reply.status, text: async () => text };
}

beforeAll(() => {
  process.env.EXPO_PUBLIC_API_URL = 'http://api.test';
});

beforeEach(async () => {
  items.clear();
  jest.clearAllMocks();
  await saveDeviceSession(session);
  replies = {
    schedule: { status: 200, body: emptySchedule },
    consent: { status: 204 },
    elder: { status: 200, body: { pronoun: null } },
    'checkin-schedule': saved(null),
  };
  fetchMock = jest.fn(async (url: string) => {
    const reply = replies[url.split('/').pop()!];
    if (reply === 'offline') throw new TypeError('Network request failed');
    if (reply === 'pending') {
      return new Promise((resolve) => (finish = (r) => resolve(respond(r as Exclude<Reply, string>))));
    }
    return respond(reply);
  });
  global.fetch = fetchMock as unknown as typeof fetch;
});

const open = (url: string) => renderRouter(APP_DIR, { initialUrl: url });
const button = (name: string) => screen.getByRole('button', { name });
const press = (name: string) => fireEvent.press(button(name));
const calls = (route: string) => fetchMock.mock.calls.filter(([url]) => url.endsWith(`/${route}`));
const sent = (route: string) => calls(route).map(([, init]) => JSON.parse(init.body));
const shown = () => screen.getByTestId('chosen-time').props.accessibilityLabel;
// Dois toques no mesmo ciclo, antes de a tela se redesenhar.
async function doubleTap(name: string) {
  const target = button(name);
  await act(async () => {
    target.props.onClick?.({ persist: () => {} });
    target.props.onClick?.({ persist: () => {} });
  });
}

async function openPronoun() {
  await open('/elder');
  expect(await screen.findByRole('header', { name: ptBR.pronoun.title })).toBeOnTheScreen();
}

async function openWakeTime() {
  await openPronoun();
  await press(ptBR.pronoun.she);
  expect(screen).toHavePathname('/elder/wake-time');
}

describe('entrada', () => {
  test('sem agenda, vai para a primeira pergunta, sem voltar', async () => {
    await openPronoun();

    expect(screen).toHavePathname('/elder/pronoun');
    expect(router.canGoBack()).toBe(false);
  });

  test('com agenda, mostra a tela do idoso', async () => {
    replies.schedule = { status: 200, body: schedule };

    await open('/elder');

    expect(await screen.findByText(ptBR.screens.elder)).toBeOnTheScreen();
    expect(screen).toHavePathname('/elder');
  });

  test('sem sessão, a pergunta do pronome volta ao início', async () => {
    items.clear();

    await open('/elder/pronoun');

    expect(await screen.findByRole('header', { name: ptBR.onboarding.title })).toBeOnTheScreen();
  });
});

describe('pronome', () => {
  test.each([
    [ptBR.pronoun.she, 'she'],
    [ptBR.pronoun.he, 'he'],
    ['Só o meu nome: Maria', null],
  ])('"%s" manda %s', async (label, pronoun) => {
    await openPronoun();

    await press(label);

    expect(sent('elder')).toEqual([{ pronoun }]);
    expect(screen).toHavePathname('/elder/wake-time');
  });

  test('nenhuma opção vem marcada', async () => {
    await openPronoun();

    const options = screen.getAllByRole('button');
    expect(options).toHaveLength(3);
    for (const option of options) expect(option).not.toBeSelected();
  });

  test('dois toques fazem um pedido; "Voltar" da hora acha os botões liberados', async () => {
    await openPronoun();
    replies.elder = 'pending';

    await doubleTap(ptBR.pronoun.she);

    expect(calls('elder')).toHaveLength(1);
    expect(button(ptBR.pronoun.he)).toBeDisabled();
    await act(async () => finish({ status: 200, body: { pronoun: 'she' } }));
    await press(ptBR.wakeTime.back);
    expect(screen).toHavePathname('/elder/pronoun');
    expect(button(ptBR.pronoun.he)).toBeEnabled();
  });

  test('erro mantém a tela', async () => {
    await openPronoun();
    replies.elder = 'offline';

    await press(ptBR.pronoun.he);

    expect(screen.getByText(ptBR.errors.network)).toBeOnTheScreen();
    expect(screen).toHavePathname('/elder/pronoun');
    expect(button(ptBR.pronoun.he)).toBeEnabled();
  });

  test('celular desconectado leva à tela própria, sem voltar', async () => {
    await openPronoun();
    replies.elder = fail(401, 'device_revoked');

    await press(ptBR.pronoun.he);

    expect(screen).toHavePathname('/elder/disconnected');
    expect(router.canGoBack()).toBe(false);
  });
});

describe('hora', () => {
  test('começa em 7h da manhã e cada botão muda o que diz', async () => {
    await openWakeTime();
    expect(shown()).toBe('7h da manhã');

    await press(ptBR.wakeTime.hourEarlier);
    expect(shown()).toBe('6h da manhã');
    await press(ptBR.wakeTime.hourLater);
    await press(ptBR.wakeTime.hourLater);
    expect(shown()).toBe('8h da manhã');
    await press(ptBR.wakeTime.quarterEarlier);
    expect(shown()).toBe('7h45 da manhã');
    await press(ptBR.wakeTime.quarterLater);
    await press(ptBR.wakeTime.quarterLater);
    expect(shown()).toBe('8h15 da manhã');
  });

  test('envia a hora que está na tela', async () => {
    await openWakeTime();
    await press(ptBR.wakeTime.hourLater);
    await press(ptBR.wakeTime.quarterLater);
    await press(ptBR.wakeTime.quarterLater);

    await press(ptBR.wakeTime.confirm);

    expect(sent('checkin-schedule')).toEqual([{ local_time: '08:30' }]);
    expect(screen.getByRole('header', { name: 'Anotado: você acorda às 8h30.' })).toBeOnTheScreen();
    expect(router.canGoBack()).toBe(false);
  });

  test('dois toques fazem um PUT, com tudo desativado e o voltar retido', async () => {
    const listen = jest.spyOn(BackHandler, 'addEventListener');
    await openWakeTime();
    replies['checkin-schedule'] = 'pending';
    listen.mockClear();

    await doubleTap(ptBR.wakeTime.confirm);

    expect(calls('checkin-schedule')).toHaveLength(1);
    for (const each of screen.getAllByRole('button')) expect(each).toBeDisabled();
    const handlers = listen.mock.calls.filter(([event]) => event === 'hardwareBackPress');
    expect(handlers.some(([, handler]) => (handler as () => boolean)() === true)).toBe(true);
    await act(async () => finish(saved(null)));
    expect(screen).toHavePathname('/elder/wake-time-saved');
    listen.mockRestore();
  });

  test('erro mantém a hora escolhida, e tocar de novo reenvia', async () => {
    await openWakeTime();
    await press(ptBR.wakeTime.hourLater);
    replies['checkin-schedule'] = 'offline';

    await press(ptBR.wakeTime.confirm);

    expect(screen.getByText(ptBR.errors.network)).toBeOnTheScreen();
    expect(shown()).toBe('8h da manhã');
    replies['checkin-schedule'] = saved(null);
    await press(ptBR.wakeTime.confirm);
    expect(sent('checkin-schedule')).toEqual([{ local_time: '08:00' }, { local_time: '08:00' }]);
    expect(screen).toHavePathname('/elder/wake-time-saved');
  });

  test('celular desconectado leva à tela própria, sem apagar a sessão', async () => {
    await openWakeTime();
    replies['checkin-schedule'] = fail(401, 'device_revoked');

    await press(ptBR.wakeTime.confirm);

    expect(screen).toHavePathname('/elder/disconnected');
    expect(router.canGoBack()).toBe(false);
    await expect(loadDeviceSession()).resolves.toEqual(session);
  });

  test('"Voltar" retorna ao pronome', async () => {
    await openWakeTime();

    await press(ptBR.wakeTime.back);

    expect(screen).toHavePathname('/elder/pronoun');
  });

  test('hora inválida no endereço começa em 7h', async () => {
    await open('/elder/wake-time?time=25:99');

    expect(shown()).toBe('7h da manhã');
  });
});

describe('confirmação', () => {
  test.each([
    ['07:00', ptBR.wakeTimeSaved.today],
    ['none', ptBR.wakeTimeSaved.tomorrow],
    ['20:00', 'Hoje o bom dia ainda é às 20h. A nova hora vale a partir de amanhã.'],
  ])('hoje=%s diz "%s"', async (today, text) => {
    await open(`/elder/wake-time-saved?time=07:00&today=${today}`);

    expect(screen.getByText(text)).toBeOnTheScreen();
  });

  test('"Mudar a hora" abre na hora escolhida, e "Voltar" retorna', async () => {
    await open('/elder/wake-time-saved?time=08:30&today=none');

    await press(ptBR.wakeTimeSaved.change);

    expect(shown()).toBe('8h30 da manhã');
    await press(ptBR.wakeTime.back);
    expect(screen).toHavePathname('/elder/wake-time-saved');
  });

  test('corrigir leva à confirmação nova, sem a antiga atrás', async () => {
    await open('/elder/wake-time-saved?time=08:30&today=08:30');
    await press(ptBR.wakeTimeSaved.change);
    await press(ptBR.wakeTime.hourLater);
    replies['checkin-schedule'] = saved('08:30');

    await press(ptBR.wakeTime.confirm);

    expect(screen.getByRole('header', { name: 'Anotado: você acorda às 9h30.' })).toBeOnTheScreen();
    expect(screen.getByText(ptBR.wakeTimeSaved.stillToday('8h30'))).toBeOnTheScreen();
    expect(router.canGoBack()).toBe(false);
  });

  test('"Continuar" chega à tela do idoso sem voltar', async () => {
    replies.schedule = { status: 200, body: schedule };
    await open('/elder/wake-time-saved?time=07:00&today=none');

    await press(ptBR.wakeTimeSaved.next);

    expect(await screen.findByText(ptBR.screens.elder)).toBeOnTheScreen();
    expect(router.canGoBack()).toBe(false);
  });

  test.each(['', '?time=07:00', '?time=7h&today=none', '?time=07:00&today=amanha'])(
    'parâmetros "%s" levam à tela do idoso',
    async (query) => {
      replies.schedule = { status: 200, body: schedule };

      await open(`/elder/wake-time-saved${query}`);

      expect(await screen.findByText(ptBR.screens.elder)).toBeOnTheScreen();
      expect(screen).toHavePathname('/elder');
    },
  );
});

test('caminho inteiro: termo, pronome, hora, confirmação e tela do idoso', async () => {
  replies.schedule = fail(403, 'consent_required');
  await open('/elder');
  await screen.findByRole('header', { name: ptBR.terms.title });
  replies.schedule = { status: 200, body: emptySchedule };

  await press(ptBR.terms.accept);
  await screen.findByRole('header', { name: ptBR.pronoun.title });
  await press(ptBR.pronoun.she);
  await press(ptBR.wakeTime.confirm);
  replies.schedule = { status: 200, body: schedule };
  await press(ptBR.wakeTimeSaved.next);

  expect(await screen.findByText(ptBR.screens.elder)).toBeOnTheScreen();
  const writes = fetchMock.mock.calls.filter(([, init]) => init.method !== 'GET').map(([url]) => url.split('/').pop());
  expect(writes).toEqual(['consent', 'elder', 'checkin-schedule']);
});
