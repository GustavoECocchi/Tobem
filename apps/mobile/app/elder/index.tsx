import { Redirect, useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useRef } from 'react';

import { BigButton } from '@/components/BigButton';
import { Loading } from '@/components/Loading';
import { Screen } from '@/components/Screen';
import { Title } from '@/components/Texts';
import { pendingToday } from '@/features/checkin/today';
import { ptBR } from '@/i18n/pt-BR';
import { getDeviceApi } from '@/lib/api';
import { ApiError, isDisconnected } from '@/lib/api/errors';
import { loadDeviceSession } from '@/lib/storage/device-session';
import { saveFamilyContacts } from '@/lib/storage/family-contacts';
import { useLoad } from '@/lib/use-load';

// Nada aqui apaga a sessão: só o toque do idoso, em /elder/disconnected ou /elder/leave.
async function findElderScreen() {
  if (!(await loadDeviceSession())) return { redirect: '/' as const };
  try {
    const schedule = await getDeviceApi().getSchedule();
    // Guardados para ligar sem internet (D43); se não der para gravar, a tela segue.
    await saveFamilyContacts(schedule.family).catch(() => {});
    // Sem agenda, falta o questionário (RF-09).
    if (schedule.schedules.length === 0) return { redirect: '/elder/pronoun' as const };
    return { redirect: null, pending: pendingToday(schedule, new Date()) };
  } catch (e) {
    if (isDisconnected(e)) return { redirect: '/elder/disconnected' as const };
    if (e instanceof ApiError && e.code === 'consent_required') return { redirect: '/elder/terms' as const };
    throw e;
  }
}

/** Tela provisória do idoso; a definitiva é do PR 6. */
export default function ElderHomeScreen() {
  const router = useRouter();
  const [state, retry] = useLoad(findElderScreen);
  const focused = useRef(false);

  // Ao voltar para cá (da resposta, por exemplo), a agenda é consultada de novo.
  useFocusEffect(
    useCallback(() => {
      if (focused.current) retry();
      focused.current = true;
    }, [retry]),
  );

  if (state.status !== 'ready') return <Loading state={state} onRetry={retry} />;
  if (state.value.redirect !== null) return <Redirect href={state.value.redirect} />;
  const { pending } = state.value;
  return (
    <Screen>
      <Title>{ptBR.screens.elder}</Title>
      {pending && (
        <BigButton
          label={ptBR.elder.goodMorning}
          onPress={() =>
            router.navigate({
              pathname: '/elder/answer',
              params: { schedule: pending.scheduleId, date: pending.localDate },
            })
          }
        />
      )}
      <BigButton label={ptBR.elder.stop} variant="secondary" onPress={() => router.navigate('/elder/leave')} />
    </Screen>
  );
}
