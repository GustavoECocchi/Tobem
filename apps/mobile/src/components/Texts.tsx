import { StyleSheet, Text, View } from 'react-native';

import { colors, fontSize } from '@/theme';

export function Title({ children }: { children: string }) {
  return (
    <Text accessibilityRole="header" style={styles.title}>
      {children}
    </Text>
  );
}

export function Body({ children }: { children: string }) {
  return <Text style={styles.body}>{children}</Text>;
}

/**
 * A região viva fica sempre montada: criada junto com o texto, o TalkBack pode não anunciar.
 * Sem erro ela sai do fluxo, para o `gap` da tela não deixar um vão.
 */
export function ErrorText({ message }: { message: string | null }) {
  return (
    <View
      testID="error-region"
      collapsable={false}
      accessibilityLiveRegion="polite"
      style={message === null && styles.empty}>
      {message !== null && <Text style={styles.error}>{message}</Text>}
    </View>
  );
}

const styles = StyleSheet.create({
  title: { color: colors.text, fontSize: fontSize.title, fontWeight: '700', textAlign: 'center' },
  body: { color: colors.text, fontSize: fontSize.body, textAlign: 'center' },
  empty: { position: 'absolute' },
  error: { color: colors.error, fontSize: fontSize.body, textAlign: 'center' },
});
