import { useEffect } from 'react';
import { BackHandler } from 'react-native';

/** Segura o voltar do Android enquanto `active`. Só dentro do app: o botão de início funciona. */
export function useHoldBack(active: boolean) {
  useEffect(() => {
    if (!active) return;
    const subscription = BackHandler.addEventListener('hardwareBackPress', () => true);
    return () => subscription.remove();
  }, [active]);
}
