import { useRouter } from 'expo-router';
import { useState } from 'react';

import { BigButton } from '@/components/BigButton';
import { Screen } from '@/components/Screen';
import { ErrorText, Title } from '@/components/Texts';
import { errorMessage } from '@/i18n/error-message';
import { ptBR } from '@/i18n/pt-BR';
import { saveFamilyProfile } from '@/lib/storage/profile';

export default function OnboardingScreen() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);

  async function chooseFamily() {
    setError(null);
    try {
      await saveFamilyProfile();
      router.replace('/family');
    } catch (e) {
      setError(errorMessage(e));
    }
  }

  return (
    <Screen>
      <Title>{ptBR.onboarding.title}</Title>
      <BigButton label={ptBR.onboarding.family} onPress={chooseFamily} />
      {/* Nada é gravado aqui: o celular só vira o do idoso quando conecta (D36). */}
      <BigButton label={ptBR.onboarding.elder} onPress={() => router.navigate('/onboarding/code')} />
      <ErrorText message={error} />
    </Screen>
  );
}
