import Constants from 'expo-constants';
import { useRouter } from 'expo-router';
import { useEffect, useRef, useState } from 'react';
import { BackHandler, Platform, StyleSheet, TextInput } from 'react-native';

import { BigButton } from '@/components/BigButton';
import { Screen } from '@/components/Screen';
import { ErrorText, Title } from '@/components/Texts';
import { errorMessage } from '@/i18n/error-message';
import { ptBR } from '@/i18n/pt-BR';
import { getDeviceApi } from '@/lib/api';
import { ApiError } from '@/lib/api/errors';
import { type DeviceSession, saveDeviceSession } from '@/lib/storage/device-session';
import { clearProfile } from '@/lib/storage/profile';
import { colors, fontSize } from '@/theme';

const CODE_LENGTH = 6;
// Códigos que não servem mais: não adianta deixá-los no campo.
const SPENT_CODES = ['pairing_code_used', 'pairing_code_expired'];

/** Texto do aparelho, cortado no limite da API; ausente vai como `undefined`. */
function deviceText(value: unknown, max: number): string | undefined {
  return typeof value === 'string' && value !== '' ? value.slice(0, max) : undefined;
}

async function pair(code: string): Promise<DeviceSession> {
  const constants = Platform.constants as unknown as { Model?: unknown; Release?: unknown };
  const result = await getDeviceApi().pair({
    code,
    platform: 'android',
    model: deviceText(constants.Model, 80),
    osVersion: deviceText(constants.Release, 30),
    appVersion: deviceText(Constants.expoConfig?.version, 30),
  });
  return {
    deviceId: result.deviceId,
    deviceToken: result.deviceToken,
    elder: result.elder,
    familyNames: result.familyNames,
  };
}

export default function PairingCodeScreen() {
  const router = useRouter();
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Conectou, mas a gravação falhou: o código já foi gasto e o token só vem uma vez.
  const [unsaved, setUnsaved] = useState(false);
  const session = useRef<DeviceSession | null>(null);
  // Trava síncrona: dois toques chegam antes de o estado `busy` ser aplicado.
  const sending = useRef(false);

  // O voltar do Android perderia a conexão que ainda não foi gravada. Só dentro do app: o botão
  // de início continua funcionando.
  const holdBack = busy || unsaved;
  useEffect(() => {
    if (!holdBack) return;
    const subscription = BackHandler.addEventListener('hardwareBackPress', () => true);
    return () => subscription.remove();
  }, [holdBack]);

  async function connect() {
    if (sending.current) return;
    sending.current = true;
    setBusy(true);
    setError(null);
    try {
      session.current ??= await pair(code);
      setUnsaved(true);
      await saveDeviceSession(session.current);
      // A sessão já vale mais que o perfil da família (D36); se não der para apagar, não importa.
      await clearProfile().catch(() => {});
      if (router.canDismiss()) router.dismissAll();
      router.replace('/elder');
    } catch (e) {
      setError(errorMessage(e));
      if (e instanceof ApiError && e.code !== null && SPENT_CODES.includes(e.code)) setCode('');
      setBusy(false);
      sending.current = false;
    }
  }

  const label = busy ? ptBR.pairing.connecting : unsaved ? ptBR.common.retry : ptBR.pairing.connect;

  return (
    <Screen>
      <Title>{ptBR.pairing.title}</Title>
      <TextInput
        accessibilityLabel={ptBR.pairing.codeLabel}
        // Sem maxLength: ele cortaria um "482 913" colado antes de o espaço sair.
        value={code}
        onChangeText={(text) => {
          setCode(text.replace(/\D/g, '').slice(0, CODE_LENGTH));
          setError(null);
        }}
        keyboardType="number-pad"
        editable={!busy && !unsaved}
        style={styles.input}
      />
      <ErrorText message={error} />
      <BigButton label={label} onPress={connect} busy={busy} disabled={code.length !== CODE_LENGTH} />
      {!unsaved && (
        <BigButton
          label={ptBR.pairing.back}
          variant="secondary"
          disabled={busy}
          onPress={() => (router.canGoBack() ? router.back() : router.replace('/onboarding'))}
        />
      )}
    </Screen>
  );
}

const styles = StyleSheet.create({
  input: {
    borderWidth: 3,
    borderColor: colors.primary,
    borderRadius: 16,
    padding: 16,
    color: colors.text,
    fontSize: fontSize.code,
    letterSpacing: 8,
    textAlign: 'center',
  },
});
