import { ActivityIndicator } from 'react-native';

import { BigButton } from '@/components/BigButton';
import { Screen } from '@/components/Screen';
import { ErrorText } from '@/components/Texts';
import { errorMessage } from '@/i18n/error-message';
import { ptBR } from '@/i18n/pt-BR';
import type { Loaded } from '@/lib/use-load';
import { colors } from '@/theme';

/** O que mostrar enquanto a tela não tem o que precisa: a espera, ou o erro com "Tentar de novo". */
export function Loading({ state, onRetry }: { state: Loaded<unknown>; onRetry: () => void }) {
  return (
    <Screen>
      {state.status === 'error' ? (
        <>
          <ErrorText message={errorMessage(state.error)} />
          <BigButton label={ptBR.common.retry} onPress={onRetry} />
        </>
      ) : (
        <ActivityIndicator size="large" color={colors.primary} />
      )}
    </Screen>
  );
}
