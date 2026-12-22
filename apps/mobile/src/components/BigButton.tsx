import { Pressable, StyleSheet, Text } from 'react-native';

import { colors, fontSize } from '@/theme';

type Props = {
  label: string;
  onPress: () => void;
  variant?: 'primary' | 'secondary';
  disabled?: boolean;
  busy?: boolean;
};

export function BigButton({ label, onPress, variant = 'primary', disabled = false, busy = false }: Props) {
  const inactive = disabled || busy;
  const secondary = variant === 'secondary';
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled: inactive, busy }}
      disabled={inactive}
      onPress={onPress}
      style={[styles.button, secondary && styles.secondary, inactive && (secondary ? styles.secondaryOff : styles.off)]}
    >
      <Text style={[styles.label, secondary && styles.secondaryLabel, inactive && secondary && styles.secondaryOffLabel]}>
        {label}
      </Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  // Só altura mínima: o botão cresce com a fonte do sistema.
  button: {
    minHeight: 64,
    padding: 16,
    borderRadius: 16,
    borderWidth: 3,
    borderColor: colors.primary,
    backgroundColor: colors.primary,
    alignItems: 'center',
    justifyContent: 'center',
  },
  off: { backgroundColor: colors.disabled, borderColor: colors.disabled },
  secondary: { backgroundColor: colors.background },
  secondaryOff: { borderColor: colors.disabled },
  label: { color: colors.onPrimary, fontSize: fontSize.body, fontWeight: '700', textAlign: 'center' },
  secondaryLabel: { color: colors.primary },
  secondaryOffLabel: { color: colors.disabled },
});
