import { useLocalSearchParams, useRouter } from 'expo-router';
import { useRef, useState } from 'react';
import { StyleSheet, Text, useWindowDimensions, View } from 'react-native';

import { BigButton } from '@/components/BigButton';
import { Screen } from '@/components/Screen';
import { Body, ErrorText, Title } from '@/components/Texts';
import { errorMessage } from '@/i18n/error-message';
import { ptBR } from '@/i18n/pt-BR';
import { getDeviceApi } from '@/lib/api';
import { isDisconnected } from '@/lib/api/errors';
import { replaceAll } from '@/lib/replace-all';
import { useHoldBack } from '@/lib/use-hold-back';
import { dayPeriod, isTime, shiftTime, spokenTime } from '@/lib/wake-time';
import { colors, fontSize, spacing } from '@/theme';

const DEFAULT_TIME = '07:00';

const STEPS = [
  [
    [ptBR.wakeTime.hourEarlier, -60],
    [ptBR.wakeTime.hourLater, 60],
  ],
  [
    [ptBR.wakeTime.quarterEarlier, -15],
    [ptBR.wakeTime.quarterLater, 15],
  ],
] as const;

export default function WakeTimeScreen() {
  const router = useRouter();
  const params = useLocalSearchParams<{ time?: string }>();
  const [time, setTime] = useState(isTime(params.time) ? params.time : DEFAULT_TIME);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Dois PUT em paralelo podem criar duas versões da agenda.
  const sending = useRef(false);
  const { fontScale } = useWindowDimensions();
  useHoldBack(busy);

  async function save() {
    if (sending.current) return;
    sending.current = true;
    setBusy(true);
    setError(null);
    try {
      const saved = await getDeviceApi().setWakeTime(time);
      replaceAll(router, {
        pathname: '/elder/wake-time-saved',
        params: { time, today: saved.todayTime ?? 'none' },
      });
    } catch (e) {
      if (isDisconnected(e)) return replaceAll(router, '/elder/disconnected');
      setError(errorMessage(e));
      setBusy(false);
      sending.current = false;
    }
  }

  return (
    <Screen>
      <Title>{ptBR.wakeTime.title}</Title>
      <Body>{ptBR.wakeTime.text}</Body>
      <View
        testID="chosen-time"
        accessible
        accessibilityLabel={`${spokenTime(time)} ${dayPeriod(time)}`}
        accessibilityLiveRegion="polite">
        <Text style={styles.time}>{spokenTime(time)}</Text>
        <Body>{dayPeriod(time)}</Body>
      </View>
      {STEPS.map((pair) => (
        <View key={pair[0][0]} style={styles.row}>
          {pair.map(([label, minutes]) => (
            // A base cresce com a fonte do sistema: com letra grande, um botão por linha.
            <View key={label} style={[styles.cell, { flexBasis: 140 * fontScale }]}>
              <BigButton
                label={label}
                variant="secondary"
                disabled={busy}
                onPress={() => {
                  setTime((current) => shiftTime(current, minutes));
                  setError(null);
                }}
              />
            </View>
          ))}
        </View>
      ))}
      <ErrorText message={error} />
      <BigButton label={ptBR.wakeTime.confirm} onPress={save} busy={busy} />
      <BigButton
        label={ptBR.wakeTime.back}
        variant="secondary"
        disabled={busy}
        onPress={() => (router.canGoBack() ? router.back() : router.replace('/elder/pronoun'))}
      />
    </Screen>
  );
}

const styles = StyleSheet.create({
  time: { color: colors.text, fontSize: fontSize.clock, fontWeight: '700', textAlign: 'center' },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing / 2 },
  cell: { flexGrow: 1 },
});
