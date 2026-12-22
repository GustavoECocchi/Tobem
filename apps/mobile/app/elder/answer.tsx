import * as Crypto from 'expo-crypto';
import { Redirect, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';

import { HoldButton } from '@/components/HoldButton';
import { Loading } from '@/components/Loading';
import { Screen } from '@/components/Screen';
import { Title } from '@/components/Texts';
import { AfterNotOk } from '@/features/checkin/AfterNotOk';
import { AfterOk } from '@/features/checkin/AfterOk';
import { ptBR } from '@/i18n/pt-BR';
import type { AnswerInput } from '@/lib/api/device';
import { loadDeviceSession } from '@/lib/storage/device-session';
import { useLoad } from '@/lib/use-load';

// Sem "Voltar" na tela nem menu; o voltar do Android funciona sempre (regra 2 do CLAUDE.md).
export default function AnswerScreen() {
  const { schedule, date } = useLocalSearchParams<{ schedule?: string; date?: string }>();
  const [state, retry] = useLoad(loadDeviceSession);
  const [event, setEvent] = useState<AnswerInput | null>(null);

  if (state.status !== 'ready') return <Loading state={state} onRetry={retry} />;
  if (state.value === null) return <Redirect href="/" />;
  if (!schedule || !date || !/^\d{4}-\d{2}-\d{2}$/.test(date)) return <Redirect href="/elder" />;

  // O id e a hora nascem uma vez, no instante da resposta: reenviar é o mesmo evento.
  function answer(value: AnswerInput['answer']) {
    const created: AnswerInput = {
      clientEventId: Crypto.randomUUID(),
      scheduleId: schedule!,
      localDate: date!,
      answer: value,
      answeredAt: new Date(),
      source: 'app',
    };
    setEvent((current) => current ?? created);
  }

  if (event?.answer === 'ok') return <AfterOk event={event} />;
  if (event?.answer === 'not_ok') return <AfterNotOk event={event} />;
  return (
    <Screen>
      <Title>{ptBR.answer.title(state.value.elder.displayName)}</Title>
      <HoldButton variant="ok" onConfirm={() => answer('ok')} />
      <HoldButton variant="not_ok" onConfirm={() => answer('not_ok')} />
    </Screen>
  );
}
