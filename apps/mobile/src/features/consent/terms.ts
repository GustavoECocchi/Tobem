// D39: o texto da tela e o do hash saem daqui.
import * as Crypto from 'expo-crypto';

import { ptBR } from '@/i18n/pt-BR';

/** "Ana vai", "Ana e João vão", "Ana, João e Rita vão". Nunca deduz gênero pelo nome. */
function whoWillKnow(names: string[]): string {
  if (names.length === 0) return ptBR.terms.family;
  if (names.length === 1) return ptBR.terms.one(names[0]);
  return ptBR.terms.many(names.slice(0, -1).join(', '), names[names.length - 1]);
}

export function termsParagraphs(familyNames: string[]): string[] {
  const t = ptBR.terms;
  return [t.greeting, t.answers(whoWillKnow(familyNames)), t.device, t.choice];
}

export function termsHash(paragraphs: string[]): Promise<string> {
  return Crypto.digestStringAsync(Crypto.CryptoDigestAlgorithm.SHA256, paragraphs.join('\n\n'));
}
