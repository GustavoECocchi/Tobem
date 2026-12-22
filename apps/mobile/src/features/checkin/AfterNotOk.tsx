import { useRouter } from 'expo-router';
import { useState } from 'react';

import { BigButton } from '@/components/BigButton';
import { Screen } from '@/components/Screen';
import { Body, ErrorText, Title } from '@/components/Texts';
import { errorMessage } from '@/i18n/error-message';
import { ptBR } from '@/i18n/pt-BR';
import type { AnswerInput } from '@/lib/api/device';
import { call } from '@/lib/call';
import { joinNames } from '@/lib/join-names';
import { replaceAll } from '@/lib/replace-all';
import { loadFamilyContacts } from '@/lib/storage/family-contacts';
import { useLoad } from '@/lib/use-load';

import { Status } from './Status';
import { useSendAnswer } from './use-send-answer';

const MAX_CALLS = 3;

/**
 * Depois do 👎 (D43): os telefones aparecem na hora, sem esperar o envio, e nenhum erro tira o idoso
 * daqui, nem o de celular desconectado.
 */
export function AfterNotOk({ event }: { event: AnswerInput }) {
  const router = useRouter();
  const [state, retry] = useSendAnswer(event);
  // Se a leitura falhar, o 192 continua na tela.
  const [stored] = useLoad(loadFamilyContacts);
  const [dialFailed, setDialFailed] = useState<string | null>(null);

  const contacts = stored.status === 'ready' ? stored.value : [];
  const callable = contacts.filter((c) => c.phone !== null).slice(0, MAX_CALLS);
  // Só quem recebe alertas foi avisado.
  const told = contacts.filter((c) => c.receivesAlerts).map((c) => c.name);

  const dial = (phone: string) => {
    setDialFailed(null);
    call(phone).catch(() => setDialFailed(phone));
  };

  const t = ptBR.afterNotOk;
  const sent = told.length > 0 ? t.sent(joinNames(told)) : t.sentFamily;
  return (
    <Screen>
      <Status>{state.status === 'sending' ? t.sending : state.status === 'sent' ? sent : t.failed}</Status>
      <ErrorText message={state.status === 'error' ? errorMessage(state.error) : null} />
      {state.status === 'error' && <BigButton label={ptBR.common.retry} onPress={retry} />}
      <Body>{t.help}</Body>
      {callable.map((contact, index) => (
        <BigButton key={index} label={t.call(contact.name)} onPress={() => dial(contact.phone!)} />
      ))}
      <BigButton label={t.samu} onPress={() => dial('192')} />
      {dialFailed !== null && <Title>{dialFailed}</Title>}
      {state.status === 'sent' && (
        <BigButton label={t.close} variant="secondary" onPress={() => replaceAll(router, '/elder')} />
      )}
    </Screen>
  );
}
