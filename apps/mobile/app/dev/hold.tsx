// Página de desenvolvimento para sentir o HoldButton num aparelho (`/dev/hold`). Nenhuma tela
// aponta para ela e nenhum usuário a vê: por isso o texto fica aqui, e nada é enviado.
import { Redirect } from 'expo-router';
import { useState } from 'react';

import { BigButton } from '@/components/BigButton';
import { HoldButton } from '@/components/HoldButton';
import { Screen } from '@/components/Screen';
import { Body } from '@/components/Texts';

export default function HoldTestScreen() {
  const [count, setCount] = useState({ ok: 0, not_ok: 0 });
  const [round, setRound] = useState(0);

  if (!__DEV__) return <Redirect href="/" />;

  return (
    <Screen>
      <HoldButton key={`ok-${round}`} variant="ok" onConfirm={() => setCount((c) => ({ ...c, ok: c.ok + 1 }))} />
      <HoldButton
        key={`not_ok-${round}`}
        variant="not_ok"
        onConfirm={() => setCount((c) => ({ ...c, not_ok: c.not_ok + 1 }))}
      />
      <Body>{`Confirmados: 👍 ${count.ok} · 👎 ${count.not_ok}`}</Body>
      <BigButton label="Recomeçar" variant="secondary" onPress={() => setRound((n) => n + 1)} />
    </Screen>
  );
}
