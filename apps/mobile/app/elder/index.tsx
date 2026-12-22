import { Redirect, useRouter } from 'expo-router';

import { BigButton } from '@/components/BigButton';
import { Loading } from '@/components/Loading';
import { Screen } from '@/components/Screen';
import { Title } from '@/components/Texts';
import { ptBR } from '@/i18n/pt-BR';
import { getDeviceApi } from '@/lib/api';
import { ApiError, isDisconnected } from '@/lib/api/errors';
import { loadDeviceSession } from '@/lib/storage/device-session';
import { useLoad } from '@/lib/use-load';

// Nada aqui apaga a sessão: só o toque do idoso, em /elder/disconnected ou /elder/leave.
async function findElderScreen() {
  if (!(await loadDeviceSession())) return '/';
  try {
    const { schedules } = await getDeviceApi().getSchedule();
    // Sem agenda, falta o questionário (RF-09).
    return schedules.length === 0 ? '/elder/pronoun' : 'home';
  } catch (e) {
    if (isDisconnected(e)) return '/elder/disconnected';
    if (e instanceof ApiError && e.code === 'consent_required') return '/elder/terms';
    throw e;
  }
}

/** Tela provisória do idoso; a definitiva é do PR 6. */
export default function ElderHomeScreen() {
  const router = useRouter();
  const [state, retry] = useLoad(findElderScreen);

  if (state.status !== 'ready') return <Loading state={state} onRetry={retry} />;
  if (state.value !== 'home') return <Redirect href={state.value} />;
  return (
    <Screen>
      <Title>{ptBR.screens.elder}</Title>
      <BigButton label={ptBR.elder.stop} variant="secondary" onPress={() => router.navigate('/elder/leave')} />
    </Screen>
  );
}
