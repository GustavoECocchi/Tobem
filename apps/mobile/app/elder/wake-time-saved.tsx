import { Redirect, useLocalSearchParams, useRouter } from 'expo-router';

import { BigButton } from '@/components/BigButton';
import { Screen } from '@/components/Screen';
import { Body, Title } from '@/components/Texts';
import { ptBR } from '@/i18n/pt-BR';
import { isTime, spokenTime } from '@/lib/wake-time';

/** `today`: a hora do bom dia de hoje segundo o servidor, ou "none" (D41). */
export default function WakeTimeSavedScreen() {
  const router = useRouter();
  const { time, today } = useLocalSearchParams<{ time?: string; today?: string }>();

  if (!isTime(time) || !(today === 'none' || isTime(today))) return <Redirect href="/elder" />;

  const t = ptBR.wakeTimeSaved;
  const when = today === 'none' ? t.tomorrow : today === time ? t.today : t.stillToday(spokenTime(today));

  return (
    <Screen>
      <Title>{t.title(spokenTime(time))}</Title>
      <Body>{when}</Body>
      <BigButton label={t.next} onPress={() => router.replace('/elder')} />
      <BigButton
        label={t.change}
        variant="secondary"
        onPress={() => router.navigate({ pathname: '/elder/wake-time', params: { time } })}
      />
    </Screen>
  );
}
