import { getApiBaseUrl, resolveApiBaseUrl } from '@/lib/api/config';

test('tira a barra final', () => {
  expect(resolveApiBaseUrl('http://10.0.2.2:8000//', true)).toBe('http://10.0.2.2:8000');
});

test.each([undefined, '', '  '])('endereço ausente (%j) lança um erro que diz o que falta', (url) => {
  expect(() => resolveApiBaseUrl(url, true)).toThrow('EXPO_PUBLIC_API_URL');
});

test('http vale em desenvolvimento e é recusado fora', () => {
  expect(resolveApiBaseUrl('http://api.test', true)).toBe('http://api.test');
  expect(() => resolveApiBaseUrl('http://api.test', false)).toThrow('https://');
  expect(resolveApiBaseUrl('https://api.test', false)).toBe('https://api.test');
});

test('getApiBaseUrl lê EXPO_PUBLIC_API_URL só quando é chamada', () => {
  const previous = process.env.EXPO_PUBLIC_API_URL;
  process.env.EXPO_PUBLIC_API_URL = 'http://env.test/';
  try {
    expect(getApiBaseUrl()).toBe('http://env.test');
  } finally {
    if (previous === undefined) delete process.env.EXPO_PUBLIC_API_URL;
    else process.env.EXPO_PUBLIC_API_URL = previous;
  }
});
