// Cliente HTTP (D35). Não registra corpo, cabeçalho nem token em log.
//
// Nenhuma requisição é repetida aqui: reenvio é da fila (PR 8), que sabe o que é idempotente,
// e dois PUT /device/checkin-schedule em paralelo podem criar duas versões da agenda.
import { ApiError } from './errors';

export type HttpMethod = 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';

export type ApiClientOptions = {
  baseUrl: string;
  /** Consultada a cada chamada. `null` = sem cabeçalho Authorization. */
  getAuthorization: () => Promise<string | null>;
  timeoutMs?: number;
};

export function createApiClient({ baseUrl, getAuthorization, timeoutMs = 15000 }: ApiClientOptions) {
  async function send(url: string, init: RequestInit): Promise<unknown> {
    let response: Response;
    let text: string;
    try {
      response = await fetch(url, init);
      text = await response.text();
    } catch {
      throw new ApiError('network');
    }

    if (!response.ok) {
      throw new ApiError('http', response.status, errorCode(text));
    }
    if (text === '') return undefined;
    try {
      return JSON.parse(text);
    } catch {
      throw new ApiError('invalid_response', response.status);
    }
  }

  async function request<T>(method: HttpMethod, path: string, body?: unknown): Promise<T> {
    const authorization = await getAuthorization();
    const headers: Record<string, string> = { Accept: 'application/json' };
    if (authorization !== null) headers.Authorization = authorization;
    if (body !== undefined) headers['Content-Type'] = 'application/json';

    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    // A corrida cobre o pedido e a leitura do corpo, mesmo que algum deles ignore o abort.
    const timeout = new Promise<never>((_, reject) => {
      timer = setTimeout(() => {
        reject(new ApiError('timeout'));
        controller.abort();
      }, timeoutMs);
    });

    try {
      const response = send(`${baseUrl}/v1${path}`, {
        method,
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
        signal: controller.signal,
      });
      return (await Promise.race([response, timeout])) as T;
    } finally {
      clearTimeout(timer);
    }
  }

  return { request };
}

/** O `error.code` da API, ou `null` se o corpo não for o erro dela (ex.: 502 em HTML). */
function errorCode(text: string): string | null {
  try {
    const code = JSON.parse(text)?.error?.code;
    return typeof code === 'string' ? code : null;
  } catch {
    return null;
  }
}

/** Para os endpoints que sempre devolvem um corpo. */
export function requireBody<T>(body: T | undefined): T {
  if (body === undefined || body === null) throw new ApiError('invalid_response');
  return body;
}
