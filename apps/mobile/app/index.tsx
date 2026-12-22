import { Redirect } from 'expo-router';
import { useEffect, useState } from 'react';
import { ActivityIndicator } from 'react-native';

import { BigButton } from '@/components/BigButton';
import { Screen } from '@/components/Screen';
import { ErrorText } from '@/components/Texts';
import { ptBR } from '@/i18n/pt-BR';
import { loadDeviceSession } from '@/lib/storage/device-session';
import { isFamilyProfile } from '@/lib/storage/profile';
import { colors } from '@/theme';

// D36: a sessão do dispositivo é o perfil do idoso e vem antes do perfil da família.
// Um erro de leitura nunca leva à escolha: o idoso conectado acharia que perdeu a conexão (D34).
async function findStart() {
  try {
    if (await loadDeviceSession()) return '/elder';
    return (await isFamilyProfile()) ? '/family' : '/onboarding';
  } catch {
    return 'error';
  }
}

export default function Index() {
  const [start, setStart] = useState<Awaited<ReturnType<typeof findStart>> | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    void findStart().then((found) => {
      if (active) setStart(found);
    });
    return () => {
      active = false;
    };
  }, [attempt]);

  if (start === null) {
    return (
      <Screen>
        <ActivityIndicator size="large" color={colors.primary} />
      </Screen>
    );
  }
  if (start === 'error') {
    return (
      <Screen>
        <ErrorText message={ptBR.errors.unknown} />
        <BigButton
          label={ptBR.common.retry}
          onPress={() => {
            setStart(null);
            setAttempt((n) => n + 1);
          }}
        />
      </Screen>
    );
  }
  return <Redirect href={start} />;
}
