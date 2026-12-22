// D36: o perfil do idoso é a própria sessão do dispositivo; só o da família é gravado à parte.
import * as SecureStore from 'expo-secure-store';

const KEY = 'tobem.familyProfile';

export async function saveFamilyProfile(): Promise<void> {
  await SecureStore.setItemAsync(KEY, 'family');
}

export async function isFamilyProfile(): Promise<boolean> {
  return (await SecureStore.getItemAsync(KEY)) === 'family';
}

export async function clearProfile(): Promise<void> {
  await SecureStore.deleteItemAsync(KEY);
}
