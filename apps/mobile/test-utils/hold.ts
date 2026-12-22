// Segurar o `HoldButton` nos testes, como o React Native entrega o toque.
import { act } from '@testing-library/react-native';

type Target = { props: Record<string, any> };

/** O dedo em (100, 200) mais o deslocamento. */
export function touch(dx = 0, dy = 0, identifier = 0) {
  const point = { identifier, pageX: 100 + dx, pageY: 200 + dy };
  return { nativeEvent: { ...point, touches: [point], changedTouches: [point] } };
}

export async function send(target: Target, handler: string, event: object = touch()) {
  await act(async () => void target.props[handler](event));
}

/** Como o sistema: só entrega o toque a quem o aceita. */
export async function press(target: Target) {
  if (target.props.onStartShouldSetResponder()) await send(target, 'onResponderGrant');
}
