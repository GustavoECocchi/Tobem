import { Redirect, useRouter } from 'expo-router';
import { useRef, useState } from 'react';

import { BigButton } from '@/components/BigButton';
import { Loading } from '@/components/Loading';
import { Screen } from '@/components/Screen';
import { ErrorText, Title } from '@/components/Texts';
import { errorMessage } from '@/i18n/error-message';
import { ptBR } from '@/i18n/pt-BR';
import { getDeviceApi } from '@/lib/api';
import type { Pronoun } from '@/lib/api/device';
import { isDisconnected } from '@/lib/api/errors';
import { replaceAll } from '@/lib/replace-all';
import { loadDeviceSession } from '@/lib/storage/device-session';
import { useHoldBack } from '@/lib/use-hold-back';
import { useLoad } from '@/lib/use-load';

export default function PronounScreen() {
  const router = useRouter();
  const [state, retry] = useLoad(loadDeviceSession);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const sending = useRef(false);
  useHoldBack(busy);

  if (state.status !== 'ready') return <Loading state={state} onRetry={retry} />;
  if (state.value === null) return <Redirect href="/" />;

  async function choose(pronoun: Pronoun) {
    if (sending.current) return;
    sending.current = true;
    setBusy(true);
    setError(null);
    try {
      await getDeviceApi().setPronoun(pronoun);
      router.navigate('/elder/wake-time');
    } catch (e) {
      if (isDisconnected(e)) return replaceAll(router, '/elder/disconnected');
      setError(errorMessage(e));
    }
    // A tela continua montada atrás da próxima: o "Voltar" de lá precisa achá-la liberada.
    sending.current = false;
    setBusy(false);
  }

  // Os três com o mesmo peso e nenhum marcado: o app nunca sugere pelo nome (D23).
  const options: [string, Pronoun][] = [
    [ptBR.pronoun.she, 'she'],
    [ptBR.pronoun.he, 'he'],
    [ptBR.pronoun.name(state.value.elder.displayName), null],
  ];

  return (
    <Screen>
      <Title>{ptBR.pronoun.title}</Title>
      <ErrorText message={error} />
      {options.map(([label, pronoun]) => (
        <BigButton key={label} label={label} variant="secondary" busy={busy} onPress={() => choose(pronoun)} />
      ))}
    </Screen>
  );
}
