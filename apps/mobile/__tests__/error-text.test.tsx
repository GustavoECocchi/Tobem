import { render, screen } from '@testing-library/react-native';

import { ErrorText } from '@/components/Texts';

test('a região viva existe sem erro e continua a mesma quando o erro aparece', async () => {
  const view = await render(<ErrorText message={null} />);
  const region = screen.getByTestId('error-region');
  expect(region.props.accessibilityLiveRegion).toBe('polite');

  await view.rerender(<ErrorText message="Falhou" />);

  expect(screen.getByTestId('error-region')).toBe(region);
  expect(screen.getByText('Falhou')).toBeOnTheScreen();
});
