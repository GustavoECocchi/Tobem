import { useCallback, useEffect, useRef, useState } from 'react';

import { getDeviceApi } from '@/lib/api';
import type { AnswerInput } from '@/lib/api/device';

export type SendState = { status: 'sending' } | { status: 'sent' } | { status: 'error'; error: unknown };

/** Envia ao montar; `retry` reenvia o mesmo evento. Um pedido por vez. */
export function useSendAnswer(event: AnswerInput): [SendState, () => void] {
  const [state, setState] = useState<SendState>({ status: 'sending' });
  const sending = useRef(false);

  const send = useCallback(() => {
    if (sending.current) return;
    sending.current = true;
    // O estado só muda na resposta; o `then` inicial também apanha um erro lançado na hora.
    void Promise.resolve()
      .then(() => getDeviceApi().sendAnswer(event))
      .then(
        () => setState({ status: 'sent' }),
        (error: unknown) => setState({ status: 'error', error }),
      )
      .finally(() => {
        sending.current = false;
      });
  }, [event]);

  useEffect(() => {
    send();
  }, [send]);

  const retry = () => {
    setState({ status: 'sending' });
    send();
  };
  return [state, retry];
}
