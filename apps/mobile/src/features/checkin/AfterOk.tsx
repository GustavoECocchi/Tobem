import { useRouter } from 'expo-router';
import { useEffect } from 'react';

import { BigButton } from '@/components/BigButton';
import { Screen } from '@/components/Screen';
import { ErrorText } from '@/components/Texts';
import { errorMessage } from '@/i18n/error-message';
import { ptBR } from '@/i18n/pt-BR';
import type { AnswerInput } from '@/lib/api/device';
import { isDisconnected } from '@/lib/api/errors';
import { replaceAll } from '@/lib/replace-all';

import { Status } from './Status';
import { useSendAnswer } from './use-send-answer';

export function AfterOk({ event }: { event: AnswerInput }) {
  const router = useRouter();
  const [state, retry] = useSendAnswer(event);
  const disconnected = state.status === 'error' && isDisconnected(state.error);

  useEffect(() => {
    if (disconnected) replaceAll(router, '/elder/disconnected');
  }, [disconnected, router]);

  const t = ptBR.afterOk;
  return (
    <Screen>
      <Status>{state.status === 'sending' ? t.sending : state.status === 'sent' ? t.sent : t.failed}</Status>
      <ErrorText message={state.status === 'error' ? errorMessage(state.error) : null} />
      {state.status === 'error' && <BigButton label={ptBR.common.retry} onPress={retry} />}
      {state.status === 'sent' && <BigButton label={t.done} onPress={() => replaceAll(router, '/elder')} />}
    </Screen>
  );
}
