export type ApiErrorKind = 'network' | 'timeout' | 'http' | 'invalid_response';

export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  readonly status: number | null;
  readonly code: string | null;

  constructor(kind: ApiErrorKind, status: number | null = null, code: string | null = null) {
    super(['ApiError', kind, status, code].filter((part) => part !== null).join(' '));
    this.name = 'ApiError';
    this.kind = kind;
    this.status = status;
    this.code = code;
  }
}

/** O servidor não reconhece mais este celular. Só estes dois códigos contam (D40). */
export function isDisconnected(error: unknown): boolean {
  return error instanceof ApiError && (error.code === 'device_revoked' || error.code === 'unauthorized');
}
