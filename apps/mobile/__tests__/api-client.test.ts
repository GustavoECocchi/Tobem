import { createApiClient } from '@/lib/api/client';
import { createFamilyApi } from '@/lib/api/family';

const BASE = 'http://api.test';

const reply = (status: number, body: string) => ({
  ok: status >= 200 && status < 300,
  status,
  text: async () => body,
});

let fetchMock: jest.Mock;

beforeEach(() => {
  fetchMock = jest.fn(async () => reply(200, '{"a":1}'));
  global.fetch = fetchMock as unknown as typeof fetch;
});

const client = (getAuthorization: () => Promise<string | null> = async () => null) =>
  createApiClient({ baseUrl: BASE, getAuthorization });

test('usa o método, o prefixo /v1 e os cabeçalhos; sem corpo não há Content-Type', async () => {
  await expect(client().request('GET', '/x')).resolves.toEqual({ a: 1 });

  const [url, init] = fetchMock.mock.calls[0];
  expect(url).toBe('http://api.test/v1/x');
  expect(init.method).toBe('GET');
  expect(init.headers).toEqual({ Accept: 'application/json' });
  expect(init.body).toBeUndefined();
});

test('com corpo, manda JSON e Content-Type', async () => {
  await client().request('POST', '/x', { b: 2 });

  const [, init] = fetchMock.mock.calls[0];
  expect(init.headers['Content-Type']).toBe('application/json');
  expect(init.body).toBe('{"b":2}');
});

test('consulta getAuthorization a cada chamada', async () => {
  const getAuthorization = jest.fn().mockResolvedValueOnce('Device um').mockResolvedValueOnce('Device dois');
  const api = client(getAuthorization);

  await api.request('GET', '/x');
  await api.request('GET', '/x');

  expect(fetchMock.mock.calls.map(([, init]) => init.headers.Authorization)).toEqual(['Device um', 'Device dois']);
});

test('a família manda Bearer e recebe id e displayName', async () => {
  fetchMock.mockResolvedValue(reply(200, '[{"id":"e1","display_name":"Maria","pronoun":null}]'));
  const api = createFamilyApi({ baseUrl: BASE, getAccessToken: async () => 'tok' });

  await expect(api.getElders()).resolves.toEqual([{ id: 'e1', displayName: 'Maria' }]);

  const [url, init] = fetchMock.mock.calls[0];
  expect(url).toBe('http://api.test/v1/family/elders');
  expect(init.headers.Authorization).toBe('Bearer tok');
});

test.each([
  [204, ''],
  [200, ''],
])('%i sem corpo devolve undefined', async (status, body) => {
  fetchMock.mockResolvedValue(reply(status, body));

  await expect(client().request('POST', '/x')).resolves.toBeUndefined();
});

test('erro da API vira ApiError com status e code', async () => {
  fetchMock.mockResolvedValue(reply(400, '{"error":{"code":"pairing_code_used","message":"x"}}'));

  await expect(client().request('POST', '/x')).rejects.toMatchObject({
    name: 'ApiError',
    kind: 'http',
    status: 400,
    code: 'pairing_code_used',
  });
});

test('502 em HTML vira ApiError http sem code', async () => {
  fetchMock.mockResolvedValue(reply(502, '<html>Bad Gateway</html>'));

  await expect(client().request('GET', '/x')).rejects.toMatchObject({ kind: 'http', status: 502, code: null });
});

test('200 com corpo que não é JSON é invalid_response', async () => {
  fetchMock.mockResolvedValue(reply(200, '<html>portal do wifi</html>'));

  await expect(client().request('GET', '/x')).rejects.toMatchObject({ kind: 'invalid_response', status: 200 });
});

test('sem corpo onde ele é obrigatório é invalid_response', async () => {
  fetchMock.mockResolvedValue(reply(200, ''));
  const api = createFamilyApi({ baseUrl: BASE, getAccessToken: async () => 'tok' });

  await expect(api.getElders()).rejects.toMatchObject({ kind: 'invalid_response' });
});

test('rede fora é network, com uma única chamada (não repete)', async () => {
  fetchMock.mockRejectedValue(new TypeError('Network request failed'));

  await expect(client().request('PUT', '/x', {})).rejects.toMatchObject({ kind: 'network', status: null });
  expect(fetchMock).toHaveBeenCalledTimes(1);
});

test('erro HTTP também não é repetido', async () => {
  fetchMock.mockResolvedValue(reply(503, ''));

  await expect(client().request('PUT', '/x', {})).rejects.toMatchObject({ status: 503 });
  expect(fetchMock).toHaveBeenCalledTimes(1);
});

describe('tempo-limite', () => {
  beforeEach(() => jest.useFakeTimers());
  afterEach(() => jest.useRealTimers());

  const never = () => new Promise<never>(() => {});

  test.each([
    ['o pedido', never],
    ['a leitura do corpo', async () => ({ ok: true, status: 200, text: never })],
  ])('quando %s demora, dá timeout e aborta', async (_, implementation) => {
    fetchMock.mockImplementation(implementation);
    const result = expect(client().request('GET', '/x')).rejects.toMatchObject({ kind: 'timeout' });

    await jest.advanceTimersByTimeAsync(15000);
    await result;

    expect(fetchMock.mock.calls[0][1].signal.aborted).toBe(true);
    expect(jest.getTimerCount()).toBe(0);
  });

  test('antes do prazo não desiste; o timer é limpo quando a resposta chega', async () => {
    await client().request('GET', '/x');

    expect(jest.getTimerCount()).toBe(0);
  });
});
