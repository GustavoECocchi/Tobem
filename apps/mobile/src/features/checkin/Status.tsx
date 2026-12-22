import { View } from 'react-native';

import { Title } from '@/components/Texts';

/** O andamento do envio, numa região viva sempre montada para o leitor de tela anunciar. */
export function Status({ children }: { children: string }) {
  return (
    <View accessibilityLiveRegion="polite" collapsable={false}>
      <Title>{children}</Title>
    </View>
  );
}
