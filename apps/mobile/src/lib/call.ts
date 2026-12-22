import { Linking } from 'react-native';

/**
 * Abre o discador com o número; quem liga é o idoso. Sem `canOpenURL` (pediria declarar consultas no
 * Android 11+) e sem permissão de ligação.
 */
export async function call(phone: string): Promise<void> {
  const plus = phone.trim().startsWith('+') ? '+' : '';
  await Linking.openURL(`tel:${plus}${phone.replace(/\D/g, '')}`);
}
