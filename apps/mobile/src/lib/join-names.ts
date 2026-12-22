import { ptBR } from '@/i18n/pt-BR';

/** "Ana", "Ana e João", "Ana, João e Rita". */
export function joinNames(names: string[]): string {
  if (names.length < 2) return names.join('');
  return `${names.slice(0, -1).join(', ')} ${ptBR.common.and} ${names[names.length - 1]}`;
}
