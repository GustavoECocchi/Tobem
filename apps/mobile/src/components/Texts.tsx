import { StyleSheet, Text } from 'react-native';

import { colors, fontSize } from '@/theme';

export function Title({ children }: { children: string }) {
  return (
    <Text accessibilityRole="header" style={styles.title}>
      {children}
    </Text>
  );
}

/** Aparece só quando há erro, e o leitor de tela anuncia. */
export function ErrorText({ message }: { message: string | null }) {
  if (message === null) return null;
  return (
    <Text accessibilityLiveRegion="polite" style={styles.error}>
      {message}
    </Text>
  );
}

const styles = StyleSheet.create({
  title: { color: colors.text, fontSize: fontSize.title, fontWeight: '700', textAlign: 'center' },
  error: { color: colors.error, fontSize: fontSize.body, textAlign: 'center' },
});
