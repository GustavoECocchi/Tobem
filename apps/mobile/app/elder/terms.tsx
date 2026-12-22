import { Redirect, useRouter } from 'expo-router';
import { useRef, useState } from 'react';

import { BigButton } from '@/components/BigButton';
import { Loading } from '@/components/Loading';
import { Screen } from '@/components/Screen';
import { Body, ErrorText, Title } from '@/components/Texts';
import { termsHash, termsParagraphs } from '@/features/consent/terms';
import { errorMessage } from '@/i18n/error-message';
import { ptBR, TERMS_VERSION } from '@/i18n/pt-BR';
import { getDeviceApi } from '@/lib/api';
import { isDisconnected } from '@/lib/api/errors';
import { loadDeviceSession } from '@/lib/storage/device-session';
import { useLoad } from '@/lib/use-load';

export default function TermsScreen() {
  const router = useRouter();
  const [state, retry] = useLoad(loadDeviceSession);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Trava síncrona: dois toques chegam antes de o estado `busy` ser aplicado.
  const sending = useRef(false);

  if (state.status !== 'ready') return <Loading state={state} onRetry={retry} />;
  if (state.value === null) return <Redirect href="/" />;
  const paragraphs = termsParagraphs(state.value.familyNames);

  async function accept() {
    if (sending.current) return;
    sending.current = true;
    const acceptedAt = new Date();
    setBusy(true);
    setError(null);
    try {
      const textHash = await termsHash(paragraphs);
      await getDeviceApi().registerConsent({ termsVersion: TERMS_VERSION, textHash, acceptedAt });
      router.replace('/elder');
    } catch (e) {
      if (isDisconnected(e)) {
        router.replace('/elder/disconnected');
        return;
      }
      setError(errorMessage(e));
      setBusy(false);
      sending.current = false;
    }
  }

  return (
    <Screen>
      <Title>{ptBR.terms.title}</Title>
      {paragraphs.map((paragraph) => (
        <Body key={paragraph}>{paragraph}</Body>
      ))}
      <ErrorText message={error} />
      <BigButton label={ptBR.terms.accept} onPress={accept} busy={busy} />
      {/* Nada é enviado aqui: a próxima tela confirma (D39). */}
      <BigButton
        label={ptBR.terms.refuse}
        variant="secondary"
        disabled={busy}
        onPress={() => router.navigate('/elder/leave')}
      />
    </Screen>
  );
}
