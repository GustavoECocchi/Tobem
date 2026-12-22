import path from 'node:path';

import { act, render, screen } from '@testing-library/react-native';
import { fireEvent, renderRouter, screen as routed } from 'expo-router/testing-library';
import * as Haptics from 'expo-haptics';
import { StyleSheet } from 'react-native';

import { HoldButton } from '@/components/HoldButton';
import { ptBR } from '@/i18n/pt-BR';
import { colors, holdColors } from '@/theme';

jest.mock('expo-haptics', () => require('../test-utils/expo-haptics'));
jest.mock('expo-secure-store', () => require('../test-utils/secure-store'));

const APP_DIR = path.resolve(__dirname, '../app');

beforeEach(() => {
  jest.useFakeTimers();
  jest.clearAllMocks();
});
afterEach(() => jest.useRealTimers());

const onConfirm = jest.fn();
const button = (name: string = ptBR.checkin.ok) => screen.getByRole('button', { name });
const wait = (ms: number) => act(() => void jest.advanceTimersByTime(ms));

/** Um evento de toque como o React Native entrega, com o dedo 0 em (100, 200) mais o deslocamento. */
function touch(dx = 0, dy = 0, identifier = 0) {
  const point = { identifier, pageX: 100 + dx, pageY: 200 + dy };
  return { nativeEvent: { ...point, touches: [point], changedTouches: [point] } };
}

async function send(handler: string, event: object = touch(), name?: string) {
  await act(async () => void button(name).props[handler](event));
}

/** Como o sistema: só entrega o toque a quem o aceita. */
async function press(name?: string) {
  if (!button(name).props.onStartShouldSetResponder()) return;
  await send('onResponderGrant', touch(), name);
}

async function release() {
  await send('onResponderEnd');
  await send('onResponderRelease');
}

const activate = () => send('onAccessibilityAction', { nativeEvent: { actionName: 'activate' } });
const show = (props: Partial<React.ComponentProps<typeof HoldButton>> = {}) =>
  render(<HoldButton variant="ok" onConfirm={onConfirm} {...props} />);

test('soltar em 999 ms não confirma e diz para segurar', async () => {
  await show();
  await press();
  await wait(999);
  await release();
  await wait(2000);

  expect(onConfirm).not.toHaveBeenCalled();
  expect(screen.getByText(ptBR.checkin.holdLonger)).toBeOnTheScreen();
});

test('segurar 1000 ms confirma, ainda com o dedo na tela, e uma vez só', async () => {
  await show();
  await press();
  await wait(1000);
  expect(onConfirm).toHaveBeenCalledTimes(1);

  await wait(3000);
  await release();
  await press();
  await wait(3000);

  expect(onConfirm).toHaveBeenCalledTimes(1);
  expect(button()).toBeDisabled();
  expect(screen.queryByText(ptBR.checkin.holdLonger)).toBeNull();
});

test.each([
  [29, 0],
  [-29, 0],
  [0, 29],
  [0, -29],
  [20, 20],
])('tremor de (%i, %i) dp confirma', async (dx, dy) => {
  await show();
  await press();
  await send('onResponderMove', touch(dx, dy));
  await wait(1000);

  expect(onConfirm).toHaveBeenCalledTimes(1);
});

test.each([
  [31, 0],
  [-31, 0],
  [0, 31],
  [0, -31],
  [22, 22],
])('arrastar (%i, %i) dp cancela, e voltar para perto não confirma', async (dx, dy) => {
  await show();
  await press();
  await send('onResponderMove', touch(dx, dy));
  await send('onResponderMove', touch());
  await wait(2000);

  expect(onConfirm).not.toHaveBeenCalled();
  expect(screen.getByText(ptBR.checkin.holdLonger)).toBeOnTheScreen();
});

test('um segundo dedo não cancela; tirar o primeiro, sim', async () => {
  await show();
  await press();
  const second = touch(100, 100, 1).nativeEvent;
  await send('onResponderMove', { nativeEvent: { ...second, touches: [touch().nativeEvent, second] } });
  await wait(100);
  expect(screen.queryByText(ptBR.checkin.holdLonger)).toBeNull();
  await send('onResponderEnd', touch(100, 100, 1));
  await wait(500);
  await send('onResponderEnd', touch());
  await wait(2000);

  expect(onConfirm).not.toHaveBeenCalled();
});

test('o sistema tomar o toque cancela, e a rolagem não pode pedi-lo', async () => {
  await show();
  await press();
  expect(button().props.onResponderTerminationRequest()).toBe(false);
  await send('onResponderTerminate');
  await wait(2000);

  expect(onConfirm).not.toHaveBeenCalled();
});

test('dois toques curtos não somam tempo, e a nova tentativa volta a dizer "(segure)"', async () => {
  await show();
  await press();
  await wait(600);
  await release();
  await press();
  expect(screen.getByText(ptBR.checkin.hold)).toBeOnTheScreen();
  await wait(600);
  await release();
  await wait(2000);

  expect(onConfirm).not.toHaveBeenCalled();
});

test('desmontar no meio não confirma', async () => {
  const view = await show();
  await press();
  await wait(500);
  await view.unmount();
  await wait(2000);

  expect(onConfirm).not.toHaveBeenCalled();
});

test('desativar no meio cancela', async () => {
  const view = await show();
  await press();
  await wait(500);
  await view.rerender(<HoldButton variant="ok" onConfirm={onConfirm} disabled />);
  await wait(2000);

  expect(onConfirm).not.toHaveBeenCalled();
});

test('desativado não reage ao dedo nem ao leitor de tela', async () => {
  await show({ disabled: true });
  await press();
  await wait(2000);
  await activate();

  expect(onConfirm).not.toHaveBeenCalled();
  expect(button()).toBeDisabled();
});

test('vibra leve no começo e de sucesso ao confirmar', async () => {
  await show();
  await press();
  expect(Haptics.impactAsync).toHaveBeenCalledWith(Haptics.ImpactFeedbackStyle.Light);
  expect(Haptics.notificationAsync).not.toHaveBeenCalled();
  await wait(1000);

  expect(Haptics.notificationAsync).toHaveBeenCalledWith(Haptics.NotificationFeedbackType.Success);
});

test('com a vibração falhando, confirma igual', async () => {
  jest.mocked(Haptics.impactAsync).mockRejectedValueOnce(new Error('sem motor'));
  jest.mocked(Haptics.notificationAsync).mockImplementationOnce(() => {
    throw new Error('sem módulo');
  });
  await show();
  await press();
  await wait(1000);

  expect(onConfirm).toHaveBeenCalledTimes(1);
});

test('o leitor de tela confirma direto, uma vez só', async () => {
  await show();
  expect(button().props).toMatchObject({
    accessibilityRole: 'button',
    accessibilityLabel: ptBR.checkin.ok,
    accessibilityHint: ptBR.checkin.screenReaderHint,
    accessibilityActions: [{ name: 'activate' }],
  });

  await activate();
  await activate();

  expect(onConfirm).toHaveBeenCalledTimes(1);
  expect(button()).toBeDisabled();
});

test('👍 e 👎 têm o mesmo tempo e a mesma altura mínima', async () => {
  const notOk = jest.fn();
  await render(
    <>
      <HoldButton variant="ok" onConfirm={onConfirm} />
      <HoldButton variant="not_ok" onConfirm={notOk} />
    </>,
  );
  const height = (name: string) => StyleSheet.flatten(button(name).props.style).minHeight;
  expect(height(ptBR.checkin.ok)).toBe(140);
  expect(height(ptBR.checkin.not_ok)).toBe(140);

  await press(ptBR.checkin.ok);
  await press(ptBR.checkin.not_ok);
  await wait(999);
  expect(onConfirm).not.toHaveBeenCalled();
  expect(notOk).not.toHaveBeenCalled();
  await wait(1);
  expect(onConfirm).toHaveBeenCalledTimes(1);
  expect(notOk).toHaveBeenCalledTimes(1);
});

function luminance(hex: string) {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

test.each(Object.values(holdColors).flatMap((c) => [c.background, c.fill]))(
  'o texto tem contraste ≥ 7:1 sobre %s',
  (surface) => {
    expect((luminance(surface) + 0.05) / (luminance(colors.text) + 0.05)).toBeGreaterThanOrEqual(7);
  },
);

describe('/dev/hold', () => {
  const holdOk = async () => {
    const target = routed.getByRole('button', { name: ptBR.checkin.ok });
    if (!target.props.onStartShouldSetResponder()) return;
    await act(async () => void target.props.onResponderGrant(touch()));
    await wait(1000);
  };

  test('conta as confirmações e "Recomeçar" deixa segurar de novo', async () => {
    await renderRouter(APP_DIR, { initialUrl: '/dev/hold' });

    await holdOk();
    await holdOk();
    expect(routed.getByText('Confirmados: 👍 1 · 👎 0')).toBeOnTheScreen();
    await fireEvent.press(routed.getByRole('button', { name: 'Recomeçar' }));
    await holdOk();

    expect(routed.getByText('Confirmados: 👍 2 · 👎 0')).toBeOnTheScreen();
  });

  test('fora do desenvolvimento, vai para o início', async () => {
    const dev = globalThis as unknown as { __DEV__: boolean };
    dev.__DEV__ = false;
    try {
      await renderRouter(APP_DIR, { initialUrl: '/dev/hold' });
      await wait(0);

      expect(routed).not.toHavePathname('/dev/hold');
      expect(routed.queryByText('Recomeçar')).toBeNull();
    } finally {
      dev.__DEV__ = true;
    }
  });
});
