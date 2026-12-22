import { useRouter } from 'expo-router';
import { useState } from 'react';
import { Text } from 'react-native';

import { BigButton } from '@/components/BigButton';
import { Screen } from '@/components/Screen';
import { ErrorText } from '@/components/Texts';
import { errorMessage } from '@/i18n/error-message';
import { ptBR } from '@/i18n/pt-BR';
import { clearProfile } from '@/lib/storage/profile';
import { colors, fontSize } from '@/theme';

// Provisória: o PR 9a troca esta tela pelo login.
export default function FamilyHomeScreen() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);

  async function backToChoice() {
    setError(null);
    try {
      await clearProfile();
      router.replace('/onboarding');
    } catch (e) {
      setError(errorMessage(e));
    }
  }

  return (
    <Screen>
      <Text style={{ color: colors.text, fontSize: fontSize.body, textAlign: 'center' }}>{ptBR.screens.family}</Text>
      <BigButton label={ptBR.family.backToChoice} variant="secondary" onPress={backToChoice} />
      <ErrorText message={error} />
    </Screen>
  );
}
