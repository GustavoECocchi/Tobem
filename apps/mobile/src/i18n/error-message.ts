import { ApiError } from '@/lib/api/errors';

import { ptBR } from './pt-BR';

type ErrorKey = keyof typeof ptBR.errors;

const isKnown = (code: string): code is ErrorKey => Object.prototype.hasOwnProperty.call(ptBR.errors, code);

/** O texto para a pessoa. Nunca usa o `message` da API, que pode ser técnico. */
export function errorMessage(error: unknown): string {
  if (!(error instanceof ApiError)) return ptBR.errors.unknown;
  if (error.kind === 'network' || error.kind === 'timeout') return ptBR.errors[error.kind];
  if (error.code !== null && isKnown(error.code)) return ptBR.errors[error.code];
  return ptBR.errors.unknown;
}
