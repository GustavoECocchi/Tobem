// Contraste de texto ≥ 7:1 (docs/04). Fonte mínima 24 nas telas.
export const colors = {
  background: '#FFFFFF',
  text: '#111111', // 18,9:1 no fundo
  primary: '#0B3D91', // 10,0:1 com branco
  onPrimary: '#FFFFFF',
  disabled: '#4A4A4A', // 8,9:1 com branco
  error: '#8A0000', // 10,4:1 no fundo
} as const;

// HoldButton (docs/04): fundo claro, borda forte e a "luz" em tom médio. O texto escuro fica
// acima de 7:1 sobre o fundo e sobre a luz.
export const holdColors = {
  ok: { background: '#F1F8F1', fill: '#81C784', border: '#1B5E20' },
  not_ok: { background: '#FDF3F3', fill: '#EF9A9A', border: '#8A0000' },
} as const;

export const fontSize = { body: 24, title: 30, code: 36, clock: 56 } as const;
export const spacing = 24;
