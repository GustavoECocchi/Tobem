export function resolveApiBaseUrl(url: string | undefined, isDev: boolean): string {
  const base = url?.trim().replace(/\/+$/, '');
  if (!base) {
    throw new Error('EXPO_PUBLIC_API_URL não está definida. Copie apps/mobile/.env.example para .env.');
  }
  if (!isDev && !base.startsWith('https://')) {
    throw new Error('EXPO_PUBLIC_API_URL precisa começar com https:// fora do desenvolvimento (docs/09).');
  }
  return base;
}

export function getApiBaseUrl(): string {
  // O nome precisa aparecer inteiro: o Expo o substitui em tempo de build.
  return resolveApiBaseUrl(process.env.EXPO_PUBLIC_API_URL, __DEV__);
}
