import { useRouter } from 'expo-router';
import { useRef, useState } from 'react';

import { BigButton } from '@/components/BigButton';
import { Screen } from '@/components/Screen';
import { Body, ErrorText } from '@/components/Texts';
import { errorMessage } from '@/i18n/error-message';
import { ptBR } from '@/i18n/pt-BR';
import { clearDeviceSession } from '@/lib/storage/device-session';

export default function DisconnectedScreen() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const clearing = useRef(false);

  async function newCode() {
    if (clearing.current) return;
    clearing.current = true;
    setError(null);
    try {
      await clearDeviceSession();
      if (router.canDismiss()) router.dismissAll();
      router.replace('/onboarding/code');
    } catch (e) {
      setError(errorMessage(e));
      clearing.current = false;
    }
  }

  return (
    <Screen>
      <Body>{ptBR.disconnected.text}</Body>
      <ErrorText message={error} />
      <BigButton label={ptBR.disconnected.newCode} onPress={newCode} />
    </Screen>
  );
}
