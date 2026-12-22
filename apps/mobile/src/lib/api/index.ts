import { loadDeviceSession } from '@/lib/storage/device-session';

import { getApiBaseUrl } from './config';
import { createDeviceApi } from './device';

/** O cliente do celular do idoso, com o endereço da configuração e o token da sessão salva. */
export function getDeviceApi() {
  return createDeviceApi({
    baseUrl: getApiBaseUrl(),
    getToken: async () => (await loadDeviceSession())?.deviceToken ?? null,
  });
}
