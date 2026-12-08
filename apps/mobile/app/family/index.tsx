import { Text, View } from 'react-native';

import { ptBR } from '@/i18n/pt-BR';

export default function FamilyHomeScreen() {
  return (
    <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}>
      <Text style={{ fontSize: 24 }}>{ptBR.screens.family}</Text>
    </View>
  );
}
