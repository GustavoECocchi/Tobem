// SHA-256 de verdade, sem o módulo nativo.
import { createHash, randomUUID as nodeRandomUUID } from 'node:crypto';

export const CryptoDigestAlgorithm = { SHA256: 'SHA-256' } as const;

export const digestStringAsync = jest.fn(async (_algorithm: string, data: string) =>
  createHash('sha256').update(data, 'utf8').digest('hex'),
);

export const randomUUID = jest.fn(() => nodeRandomUUID() as string);
