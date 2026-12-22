import { createHash } from 'node:crypto';
import path from 'node:path';

import { router } from 'expo-router';
import { act, fireEvent, renderRouter, screen } from 'expo-router/testing-library';
import * as SecureStore from 'expo-secure-store';

import { termsParagraphs } from '@/features/consent/terms';
import { ptBR } from '@/i18n/pt-BR';
import { loadDeviceSession, saveDeviceSession } from '@/lib/storage/device-session';

import { items } from '../test-utils/secure-store';

jest.mock('expo-secure-store', () => require('../test-utils/secure-store'));
jest.mock('expo-crypto', () => require('../test-utils/expo-crypto'));

const APP_DIR = path.resolve(__dirname, '../app');
const session = {
  deviceId: 'd1',
  deviceToken: 't1',
  elder: { id: 'e1', displayName: 'Maria' },
  familyNames: ['Ana', 'João'],
};
const schedule = {
  elder: { display_name: 'Maria', timezone: 'America/Sao_Paulo' },
  params: { retry_interval_min: 10, max_device_retries: 2, early_window_min: 180 },
  schedules: [],
  pauses: [],
  answered: [],
};

type Reply = { status: number; body?: unknown } | 'offline' | 'pending';
const ok: Reply = { status: 200, body: schedule };
const fail = (status: number, code: string): Reply => ({ status, body: { error: { code, message: 'x' } } });

// Uma resposta por rota; o teste troca o que precisar.
let replies: Record<string, Reply>;
let fetchMock: jest.Mock;
let finish: (reply: Reply) => void;

function respond(reply: Exclude<Reply, 'offline' | 'pending'>) {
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
  replies = { schedule: ok, consent: { status: 204 }, leave: { status: 204 } };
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
// Dois toques no mesmo ciclo, antes de a tela se redesenhar.
async function doubleTap(name: string) {
  const target = button(name);
  await act(async () => {
    target.props.onClick?.({ persist: () => {} });
    target.props.onClick?.({ persist: () => {} });
  });
}

async function openTerms() {
  replies.schedule = fail(403, 'consent_required');
  await open('/elder');
  expect(await screen.findByRole('header', { name: ptBR.terms.title })).toBeOnTheScreen();
}

async function openLeaveFromHome() {
  await open('/elder');
  await fireEvent.press(await screen.findByRole('button', { name: ptBR.elder.stop }));
  expect(await screen.findByRole('header', { name: ptBR.leave.title })).toBeOnTheScreen();
}

describe('entrada do idoso', () => {
  test('com o termo aceito mostra a tela do idoso', async () => {
    await open('/elder');

    expect(await screen.findByRole('button', { name: ptBR.elder.stop })).toBeOnTheScreen();
    expect(screen).toHavePathname('/elder');
  });

  test.each([
    [fail(403, 'consent_required'), '/elder/terms'],
    [fail(401, 'device_revoked'), '/elder/disconnected'],
    [fail(401, 'unauthorized'), '/elder/disconnected'],
  ])('%j leva a %s', async (reply, pathname) => {
    replies.schedule = reply;

    await open('/elder');

    await screen.findAllByRole('button');
    expect(screen).toHavePathname(pathname);
    expect(router.canGoBack()).toBe(false);
  });

  test.each([['offline' as const], [fail(500, 'x')], [fail(403, 'forbidden')]])(
    'erro %j não apaga a sessão nem desconecta; "Tentar de novo" consulta outra vez',
    async (reply) => {
      replies.schedule = reply;
      await open('/elder');

      const retry = await screen.findByRole('button', { name: ptBR.common.retry });
      expect(screen).toHavePathname('/elder');
      await expect(loadDeviceSession()).resolves.toEqual(session);
      expect(SecureStore.deleteItemAsync).not.toHaveBeenCalled();

      replies.schedule = ok;
      await fireEvent.press(retry);
      expect(await screen.findByRole('button', { name: ptBR.elder.stop })).toBeOnTheScreen();
    },
  );

  test.each(['/elder', '/elder/terms', '/elder/leave'])('sem sessão, %s volta ao início', async (url) => {
    items.clear();

    await open(url);

    expect(await screen.findByRole('header', { name: ptBR.onboarding.title })).toBeOnTheScreen();
    expect(fetchMock).not.toHaveBeenCalled();
  });
});

describe('celular desconectado', () => {
  test('a sessão fica até o toque, que a apaga e abre o código, sem voltar', async () => {
    replies.schedule = fail(401, 'device_revoked');
    await open('/elder');
    expect(await screen.findByText(ptBR.disconnected.text)).toBeOnTheScreen();
    await expect(loadDeviceSession()).resolves.toEqual(session);

    await press(ptBR.disconnected.newCode);

    await expect(loadDeviceSession()).resolves.toBeNull();
    expect(screen).toHavePathname('/onboarding/code');
    expect(router.canGoBack()).toBe(false);
  });

  test('se apagar falhar, mostra o erro e fica', async () => {
    jest.mocked(SecureStore.deleteItemAsync).mockRejectedValueOnce(new Error('falhou'));
    await open('/elder/disconnected');

    await press(ptBR.disconnected.newCode);

    expect(screen.getByText(ptBR.errors.unknown)).toBeOnTheScreen();
    expect(screen).toHavePathname('/elder/disconnected');
  });
});

describe('termo', () => {
  test('o aceite leva a versão, a hora e o SHA-256 do texto que está na tela', async () => {
    await openTerms();
    const shown = termsParagraphs(session.familyNames).map(
      (paragraph) => screen.getByText(paragraph).props.children as string,
    );
    expect(shown[1]).toContain('Ana e João vão saber');
    replies.schedule = ok;
    const before = Date.now();

    await press(ptBR.terms.accept);

    const body = JSON.parse(calls('consent')[0][1].body);
    expect(body.terms_version).toBe('2026-12-21');
    expect(body.text_hash).toBe(createHash('sha256').update(shown.join('\n\n')).digest('hex'));
    expect(Date.parse(body.accepted_at)).toBeGreaterThanOrEqual(before);
    expect(await screen.findByRole('button', { name: ptBR.elder.stop })).toBeOnTheScreen();
    expect(screen).toHavePathname('/elder');
    expect(router.canGoBack()).toBe(false);
  });

  test('dois toques fazem um só pedido, com os botões desativados', async () => {
    await openTerms();
    replies.consent = 'pending';

    await doubleTap(ptBR.terms.accept);

    expect(calls('consent')).toHaveLength(1);
    expect(button(ptBR.terms.accept)).toBeBusy();
    expect(button(ptBR.terms.refuse)).toBeDisabled();
    replies.schedule = ok;
    await act(async () => finish({ status: 204 }));
    expect(screen).toHavePathname('/elder');
  });

  test('erro mantém a tela, e tocar de novo reenvia', async () => {
    await openTerms();
    replies.consent = 'offline';

    await press(ptBR.terms.accept);

    expect(screen.getByText(ptBR.errors.network)).toBeOnTheScreen();
    expect(screen).toHavePathname('/elder/terms');
    replies.consent = { status: 204 };
    replies.schedule = ok;
    await press(ptBR.terms.accept);
    expect(calls('consent')).toHaveLength(2);
    expect(screen).toHavePathname('/elder');
  });

  test('celular desconectado no aceite leva à tela própria', async () => {
    await openTerms();
    replies.consent = fail(401, 'device_revoked');

    await press(ptBR.terms.accept);

    expect(screen).toHavePathname('/elder/disconnected');
  });

  test('"Não quero" abre a confirmação sem enviar nada, e "Voltar" retorna ao termo', async () => {
    await openTerms();

    await press(ptBR.terms.refuse);
    expect(await screen.findByRole('header', { name: ptBR.leave.title })).toBeOnTheScreen();
    await press(ptBR.leave.back);

    expect(screen).toHavePathname('/elder/terms');
    expect(calls('consent')).toHaveLength(0);
    expect(calls('leave')).toHaveLength(0);
  });
});

describe('sair', () => {
  async function expectGoodbye() {
    expect(await screen.findByText(ptBR.goodbye.text)).toBeOnTheScreen();
    expect(screen).toHavePathname('/elder/goodbye');
    expect(router.canGoBack()).toBe(false);
  }

  test('"Voltar" retorna à tela do idoso sem pedido', async () => {
    await openLeaveFromHome();

    await press(ptBR.leave.back);

    expect(screen).toHavePathname('/elder');
    expect(calls('leave')).toHaveLength(0);
  });

  test('confirmar chama a saída uma vez, apaga a sessão e se despede', async () => {
    await openLeaveFromHome();
    replies.leave = 'pending';

    await doubleTap(ptBR.leave.confirm);

    expect(calls('leave')).toHaveLength(1);
    expect(calls('leave')[0][1].method).toBe('POST');
    expect(button(ptBR.leave.back)).toBeDisabled();
    await expect(loadDeviceSession()).resolves.toEqual(session);
    await act(async () => finish({ status: 204 }));

    await expectGoodbye();
    await expect(loadDeviceSession()).resolves.toBeNull();
    await press(ptBR.goodbye.start);
    expect(screen).toHavePathname('/onboarding');
  });

  test('a partir do "Não quero" do termo, sem voltar a ele', async () => {
    await openTerms();
    await press(ptBR.terms.refuse);

    await fireEvent.press(await screen.findByRole('button', { name: ptBR.leave.confirm }));

    await expectGoodbye();
    await expect(loadDeviceSession()).resolves.toBeNull();
  });

  test.each(['device_revoked', 'unauthorized'])('%s conta como já saiu', async (code) => {
    await openLeaveFromHome();
    replies.leave = fail(401, code);

    await press(ptBR.leave.confirm);

    await expectGoodbye();
    await expect(loadDeviceSession()).resolves.toBeNull();
  });

  test.each([['offline' as const], [fail(500, 'x')]])('erro %j mantém a tela e a sessão', async (reply) => {
    await openLeaveFromHome();
    replies.leave = reply;

    await press(ptBR.leave.confirm);

    expect(screen).toHavePathname('/elder/leave');
    expect(button(ptBR.leave.confirm)).toBeEnabled();
    await expect(loadDeviceSession()).resolves.toEqual(session);
  });

  test('se apagar a sessão falhar, a despedida aparece mesmo assim', async () => {
    jest.mocked(SecureStore.deleteItemAsync).mockRejectedValueOnce(new Error('falhou'));
    await openLeaveFromHome();

    await press(ptBR.leave.confirm);

    await expectGoodbye();
  });
});
