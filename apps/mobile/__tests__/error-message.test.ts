import { errorMessage } from '@/i18n/error-message';
import { ptBR } from '@/i18n/pt-BR';
import { createApiClient } from '@/lib/api/client';
import { ApiError } from '@/lib/api/errors';

// Os códigos do docs/07 que o app pode receber.
const API_CODES = [
  'pairing_code_invalid',
  'pairing_code_expired',
  'pairing_code_used',
  'device_revoked',
  'unauthorized',
  'forbidden',
  'not_found',
  'consent_required',
  'validation_error',
] as const;

test.each(API_CODES)('%s tem o seu texto', (code) => {
  expect(errorMessage(new ApiError('http', 400, code))).toBe(ptBR.errors[code]);
});

test('cada texto é diferente dos outros', () => {
  const texts = Object.values(ptBR.errors);

  expect(new Set(texts).size).toBe(texts.length);
});

test.each(['network', 'timeout'] as const)('%s tem o seu texto', (kind) => {
  expect(errorMessage(new ApiError(kind))).toBe(ptBR.errors[kind]);
});

test.each([
  ['código desconhecido', new ApiError('http', 500, 'internal_error')],
  ['código que é nome de propriedade', new ApiError('http', 500, 'toString')],
  ['sem código', new ApiError('http', 502)],
  ['resposta inválida', new ApiError('invalid_response', 200)],
  ['erro comum', new Error('detalhe técnico')],
  ['não é erro', 'falhou'],
])('%s dá o texto genérico', (_, error) => {
  expect(errorMessage(error)).toBe(ptBR.errors.unknown);
});

test('a mensagem da API nunca aparece', async () => {
  global.fetch = jest.fn(async () => ({
    ok: false,
    status: 422,
    text: async () => '{"error":{"code":"validation_error","message":"local_time: Input should be a valid time"}}',
  })) as unknown as typeof fetch;
  const client = createApiClient({ baseUrl: 'http://api.test', getAuthorization: async () => null });

  const error = await client.request('PUT', '/x', {}).catch((e: unknown) => e);

  expect(errorMessage(error)).toBe(ptBR.errors.validation_error);
  expect(String(error)).not.toContain('Input should');
});
