// RF-11 e docs/04: responder segurando. D42: só o que já vem no React Native, mais a vibração.
import * as Haptics from 'expo-haptics';
import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { Animated, Easing, type GestureResponderEvent, StyleSheet, Text, View } from 'react-native';

import { ptBR } from '@/i18n/pt-BR';
import { colors, fontSize, holdColors, spacing } from '@/theme';

export const HOLD_MS = 1000;
/** Mão trêmula: até aqui, em dp, a partir do ponto inicial, não cancela. */
const TOLERANCE = 30;
const RETURN_MS = 250;
const ICONS = { ok: '👍', not_ok: '👎' } as const;

type Props = {
  variant: keyof typeof ICONS;
  /** Chamada uma única vez por montagem; para responder de novo, troque a `key`. */
  onConfirm: () => void;
  disabled?: boolean;
  holdMs?: number;
};

type Phase = 'idle' | 'holding' | 'cancelled' | 'done';

/** A vibração é só um reforço: se falhar, não impede nada nem vira erro solto. */
function vibrate(effect: () => Promise<void>) {
  try {
    void effect().catch(() => {});
  } catch {}
}

export function HoldButton({ variant, onConfirm, disabled = false, holdMs = HOLD_MS }: Props) {
  const [phase, setPhase] = useState<Phase>('idle');
  const [progress] = useState(() => new Animated.Value(0));
  // Quem decide é o temporizador, não a animação: ela pode estar desligada no sistema.
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const done = useRef(false);
  const touch = useRef({ id: -1, x: 0, y: 0 });
  const latest = useRef({ onConfirm, disabled });

  useLayoutEffect(() => {
    latest.current = { onConfirm, disabled };
  });

  function animate(toValue: number, duration: number) {
    Animated.timing(progress, { toValue, duration, easing: Easing.linear, useNativeDriver: true }).start();
  }

  function stopTimer() {
    if (timer.current === null) return false;
    clearTimeout(timer.current);
    timer.current = null;
    return true;
  }

  function cancel() {
    if (!stopTimer()) return;
    setPhase('cancelled');
    animate(0, RETURN_MS);
  }

  function confirm() {
    stopTimer();
    if (done.current || latest.current.disabled) return;
    done.current = true;
    progress.stopAnimation();
    progress.setValue(1);
    setPhase('done');
    vibrate(() => Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success));
    latest.current.onConfirm();
  }

  function start({ nativeEvent }: GestureResponderEvent) {
    stopTimer();
    touch.current = { id: nativeEvent.identifier, x: nativeEvent.pageX, y: nativeEvent.pageY };
    setPhase('holding');
    progress.setValue(0);
    animate(1, holdMs);
    vibrate(() => Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light));
    timer.current = setTimeout(confirm, holdMs);
    // No Android, impede que uma rolagem em volta tome o toque.
    return true;
  }

  function move({ nativeEvent }: GestureResponderEvent) {
    // Só conta o dedo que começou; um segundo encostado não cancela.
    const finger = (nativeEvent.touches ?? [nativeEvent]).find((t) => t.identifier === touch.current.id);
    if (finger && Math.hypot(finger.pageX - touch.current.x, finger.pageY - touch.current.y) > TOLERANCE) cancel();
  }

  function end({ nativeEvent }: GestureResponderEvent) {
    // Tirar o dedo que começou é soltar, mesmo que outro continue na tela.
    const lifted = nativeEvent.changedTouches ?? [nativeEvent];
    if (lifted.some((t) => t.identifier === touch.current.id)) cancel();
  }

  // Desativado no meio: o estado muda já na renderização; o temporizador e a luz, no efeito.
  if (disabled && phase === 'holding') setPhase('cancelled');

  useEffect(() => {
    if (!disabled || timer.current === null) return;
    clearTimeout(timer.current);
    timer.current = null;
    Animated.timing(progress, { toValue: 0, duration: RETURN_MS, useNativeDriver: true }).start();
  }, [disabled, progress]);

  useEffect(
    () => () => {
      stopTimer();
      progress.stopAnimation();
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [],
  );

  const inactive = disabled || phase === 'done';
  const color = holdColors[variant];
  const label = ptBR.checkin[variant];
  const support = phase === 'done' ? '' : phase === 'cancelled' ? ptBR.checkin.holdLonger : ptBR.checkin.hold;

  return (
    <View
      accessible
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityHint={ptBR.checkin.screenReaderHint}
      accessibilityState={{ disabled: inactive }}
      // O toque duplo do TalkBack chega como `activate`; um toque comum com o dedo, não.
      accessibilityActions={[{ name: 'activate' }]}
      onAccessibilityAction={({ nativeEvent }) => {
        if (nativeEvent.actionName === 'activate') confirm();
      }}
      onStartShouldSetResponder={() => !disabled && !done.current}
      onResponderGrant={start}
      onResponderMove={move}
      onResponderEnd={end}
      onResponderRelease={cancel}
      onResponderTerminate={cancel}
      onResponderTerminationRequest={() => false}
      style={[styles.button, { backgroundColor: color.background, borderColor: disabled ? colors.disabled : color.border }]}>
      <Animated.View
        pointerEvents="none"
        style={[styles.fill, { backgroundColor: color.fill, transform: [{ scaleY: progress }] }]}
      />
      <Text pointerEvents="none" style={styles.label}>
        {`${ICONS[variant]} ${label}`}
      </Text>
      <View pointerEvents="none" accessibilityLiveRegion="polite" collapsable={false}>
        <Text style={styles.support}>{support}</Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  // Só altura mínima: cresce com a fonte do sistema.
  button: {
    alignSelf: 'stretch',
    minHeight: 140,
    padding: spacing / 2,
    borderRadius: 24,
    borderWidth: 4,
    overflow: 'hidden',
    alignItems: 'center',
    justifyContent: 'center',
  },
  fill: { position: 'absolute', top: 0, right: 0, bottom: 0, left: 0, transformOrigin: 'bottom' },
  label: { color: colors.text, fontSize: fontSize.title, fontWeight: '700', textAlign: 'center' },
  support: { color: colors.text, fontSize: fontSize.body, textAlign: 'center' },
});
