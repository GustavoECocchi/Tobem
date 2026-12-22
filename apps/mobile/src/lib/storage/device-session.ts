// Sessão do celular do idoso (D34). O token nunca vai para log, mensagem de erro ou AsyncStorage.
import * as SecureStore from 'expo-secure-store';

import { clearFamilyContacts } from './family-contacts';

export type DeviceSession = {
  deviceId: string;
  deviceToken: string;
  elder: { id: string; displayName: string };
  /** D37: quem vai ver as respostas; o termo cita estes nomes, mesmo sem internet. */
  familyNames: string[];
};

// Uma chave só: a sessão é gravada inteira ou não é.
const KEY = 'tobem.deviceSession';

const isText = (value: unknown): value is string => typeof value === 'string' && value.length > 0;

function parseSession(raw: string): DeviceSession | null {
  try {
    const data = JSON.parse(raw);
    if (!isText(data?.deviceId) || !isText(data.deviceToken)) return null;
    if (!isText(data.elder?.id) || !isText(data.elder.displayName)) return null;
    if (!Array.isArray(data.familyNames) || !data.familyNames.every(isText)) return null;
    return {
      deviceId: data.deviceId,
      deviceToken: data.deviceToken,
      elder: { id: data.elder.id, displayName: data.elder.displayName },
      familyNames: data.familyNames,
    };
  } catch {
    return null;
  }
}

export async function saveDeviceSession(session: DeviceSession): Promise<void> {
  await SecureStore.setItemAsync(KEY, JSON.stringify(session));
}

// Erro do SecureStore sobe sem apagar nada: uma falha passageira do Keystore não pode
// virar "celular desconectado", que obrigaria o idoso a parear de novo.
export async function loadDeviceSession(): Promise<DeviceSession | null> {
  const raw = await SecureStore.getItemAsync(KEY);
  return raw === null ? null : parseSession(raw);
}

export async function clearDeviceSession(): Promise<void> {
  await SecureStore.deleteItemAsync(KEY);
  // Os contatos vão junto; uma falha neles não pode impedir de desconectar.
  await clearFamilyContacts().catch(() => {});
}
