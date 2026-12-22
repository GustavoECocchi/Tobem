// D43: nomes e telefones da família no celular do idoso, para ligar sem internet. São dados
// pessoais: ficam no SecureStore.
import * as SecureStore from 'expo-secure-store';

import type { FamilyContact } from '@/lib/api/device';

const KEY = 'tobem.familyContacts';

const isContact = (value: unknown): value is FamilyContact => {
  const c = value as FamilyContact | null;
  return (
    typeof c?.name === 'string' &&
    (c.phone === null || typeof c.phone === 'string') &&
    typeof c.receivesAlerts === 'boolean'
  );
};

export async function saveFamilyContacts(contacts: FamilyContact[]): Promise<void> {
  await SecureStore.setItemAsync(KEY, JSON.stringify(contacts));
}

/** Nada guardado ou conteúdo inválido: lista vazia. */
export async function loadFamilyContacts(): Promise<FamilyContact[]> {
  const raw = await SecureStore.getItemAsync(KEY);
  if (raw === null) return [];
  try {
    const data = JSON.parse(raw);
    return Array.isArray(data) && data.every(isContact) ? data : [];
  } catch {
    return [];
  }
}

export async function clearFamilyContacts(): Promise<void> {
  await SecureStore.deleteItemAsync(KEY);
}
