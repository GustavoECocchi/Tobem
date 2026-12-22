import { Redirect, useRouter } from 'expo-router';
import { useRef, useState } from 'react';

import { BigButton } from '@/components/BigButton';
import { Loading } from '@/components/Loading';
import { Screen } from '@/components/Screen';
import { Body, ErrorText, Title } from '@/components/Texts';
import { errorMessage } from '@/i18n/error-message';
import { ptBR } from '@/i18n/pt-BR';
import { getDeviceApi } from '@/lib/api';
import { isDisconnected } from '@/lib/api/errors';
import { clearDeviceSession, loadDeviceSession } from '@/lib/storage/device-session';
import { useHoldBack } from '@/lib/use-hold-back';
import { useLoad } from '@/lib/use-load';

export default function LeaveScreen() {
  const router = useRouter();
  // Sem sessão não há o que desconectar, e dizer que a família será avisada seria falso.
  const [state, retry] = useLoad(loadDeviceSession);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [left, setLeft] = useState(false);
  const sending = useRef(false);
  useHoldBack(busy);

  if (!left) {
    if (state.status !== 'ready') return <Loading state={state} onRetry={retry} />;
    if (state.value === null) return <Redirect href="/" />;
  }

  async function confirm() {
    if (sending.current) return;
    sending.current = true;
    setBusy(true);
    setError(null);
    try {
      await getDeviceApi().leave();
    } catch (e) {
      // Desconectado = já saiu. Qualquer outro erro: a família não foi avisada, então fica.
      if (!isDisconnected(e)) {
        setError(errorMessage(e));
        setBusy(false);
        sending.current = false;
        return;
      }
    }
    setLeft(true);
    // Se não der para apagar, o servidor responde `device_revoked` na próxima abertura.
    await clearDeviceSession().catch(() => {});
    if (router.canDismiss()) router.dismissAll();
    router.replace('/elder/goodbye');
  }

  return (
    <Screen>
      <Title>{ptBR.leave.title}</Title>
      <Body>{ptBR.leave.text}</Body>
      <ErrorText message={error} />
      <BigButton label={ptBR.leave.confirm} onPress={confirm} busy={busy} />
      <BigButton
        label={ptBR.leave.back}
        variant="secondary"
        disabled={busy}
        onPress={() => (router.canGoBack() ? router.back() : router.replace('/elder'))}
      />
    </Screen>
  );
}
