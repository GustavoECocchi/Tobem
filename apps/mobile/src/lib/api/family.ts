// Endpoints da família. Por enquanto só o que prova a autenticação; o resto entra com as telas (PR 9a).
import { createApiClient, requireBody } from './client';

export type ElderSummary = { id: string; displayName: string };

export type FamilyApiOptions = {
  baseUrl: string;
  getAccessToken: () => Promise<string | null>;
};

export function createFamilyApi({ baseUrl, getAccessToken }: FamilyApiOptions) {
  const client = createApiClient({
    baseUrl,
    getAuthorization: async () => {
      const token = await getAccessToken();
      return token === null ? null : `Bearer ${token}`;
    },
  });

  return {
    async getElders(): Promise<ElderSummary[]> {
      const elders = requireBody(await client.request<{ id: string; display_name: string }[]>('GET', '/family/elders'));
      return elders.map((elder) => ({ id: elder.id, displayName: elder.display_name }));
    },
  };
}
