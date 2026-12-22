import { render, screen } from '@testing-library/react-native';

import { BigButton } from '@/components/BigButton';

test('tem papel de botão, rótulo e está ativo por padrão', async () => {
  await render(<BigButton label="Conectar" onPress={() => {}} />);

  const button = screen.getByRole('button', { name: 'Conectar' });
  expect(button).toBeEnabled();
  expect(button).not.toBeBusy();
});

test.each([
  ['disabled', { disabled: true }, false],
  ['busy', { busy: true }, true],
])('%s aparece no estado de acessibilidade', async (_, props, busy) => {
  await render(<BigButton label="Conectar" onPress={() => {}} {...props} />);

  const button = screen.getByRole('button', { name: 'Conectar' });
  expect(button).toBeDisabled();
  expect(button.props.accessibilityState).toEqual({ disabled: true, busy });
});
