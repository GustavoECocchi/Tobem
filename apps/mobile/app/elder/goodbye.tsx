import { useRouter } from 'expo-router';

import { BigButton } from '@/components/BigButton';
import { Screen } from '@/components/Screen';
import { Body } from '@/components/Texts';
import { ptBR } from '@/i18n/pt-BR';

export default function GoodbyeScreen() {
  const router = useRouter();
  return (
    <Screen>
      <Body>{ptBR.goodbye.text}</Body>
      <BigButton label={ptBR.goodbye.start} onPress={() => router.replace('/onboarding')} />
    </Screen>
  );
}
