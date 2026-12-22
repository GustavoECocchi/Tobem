# 04 — UX e acessibilidade

## Componente central: `HoldButton`

O idoso responde **segurando** o botão. Um toque rápido nunca conta. Isso evita respostas acidentais nos dois sentidos (👍 sem querer quando está mal, 👎 sem querer quando está bem).

### Especificação

| Propriedade | Valor | Motivo |
|---|---|---|
| Tempo de segurar | 1000 ms (igual para 👍 e 👎) | Consistência para aprender; não deixar o 👎 mais difícil para quem está mal |
| Tolerância a movimento | até ~30 dp de deslocamento sem cancelar | Tremor nas mãos |
| Altura mínima | 140 dp (~22 mm) | Bem acima do mínimo de 14 mm para toque citado em pesquisa com idosos |
| Largura | largura da tela menos margens de 24 dp | Alvo enorme |
| Animação | "luz" preenchendo o botão de baixo para cima, linear durante o tempo de segurar | Feedback visual de progresso |
| Vibração | leve ao começar; vibração de sucesso ao completar | Feedback tátil |
| Confirmação | texto grande + som curto: "Bom dia enviado ✓" | Feedback auditivo/visual |
| Soltou antes | a luz volta suavemente (~250 ms) e aparece "Segure até acender" | Nunca falhar em silêncio |
| Rótulo | ícone + texto + cor ("👍 Estou bem" / "👎 Não estou bem") | Nunca depender só de cor (daltonismo) |
| Fonte | mínimo 24 sp, respeitando a escala de fonte do sistema | Baixa visão |

### Leitor de tela (TalkBack)

Com o leitor de tela ativo, o gesto de segurar fica difícil. Nesse caso:
- `accessibilityRole="button"`, rótulo "Estou bem" / "Não estou bem";
- `accessibilityHint`: "Toque duas vezes para enviar";
- a ativação padrão do leitor (toque duplo) **confirma direto**, sem exigir segurar. O botão declara a ação `activate` (`onAccessibilityAction`); um toque comum com o dedo não a dispara, então não é preciso detectar o leitor (D42).

### Implementação (D42)

`src/components/HoldButton`: o toque usa o sistema de *responder* do React Native e a luz usa `Animated` (driver nativo); a vibração é do `expo-haptics`. Quem confirma é um temporizador de `holdMs`, não a animação. Props: `variant: 'ok' | 'not_ok'`, `onConfirm`, `disabled`, `holdMs`; rótulo, ícone e cor saem da variante. Confirma uma vez por montagem. Para sentir o gesto num aparelho, há a página de desenvolvimento `/dev/hold`.

Testar no aparelho com: mão tremendo, unha, dedo molhado, luva fina, TalkBack e fonte grande.

## Telas do idoso

### 1. Tela de resposta (alarme)

```
┌─────────────────────────────┐
│   Bom dia, Maria! ☀️         │  ← título grande
│   Quinta, 9:00              │
│                             │
│ ┌─────────────────────────┐ │
│ │                         │ │
│ │    👍  Estou bem        │ │  ← botão principal, centro
│ │    (segure)             │ │
│ └─────────────────────────┘ │
│                             │
│ ┌─────────────────────────┐ │
│ │  👎  Não estou bem      │ │  ← metade de baixo
│ │     (segure)            │ │
│ └─────────────────────────┘ │
└─────────────────────────────┘
```

- Posições: o toque de idosos é mais preciso no centro e no canto inferior direito; por isso o 👍 fica no centro e o 👎 na metade de baixo.
- Nada mais na tela: sem menu, sem configurações, sem links.

### 2. Depois do 👍

- Enviando: "Enviando o seu bom dia…". Enviado: "Bom dia enviado ✓" e o botão "Pronto".
- Sem envio: "O seu bom dia ainda não foi enviado.", o motivo e "Tentar de novo".
- A reação da família entra no PR 10 e o fechar sozinho, no PR 6.

### 3. Depois do 👎

- Na hora, sem esperar o envio: "Se precisar de ajuda agora, ligue:", **Ligar para Ana** (até 3 contatos com telefone) e **Ligar 192 (SAMU)**. Se o discador não abrir, o número aparece em texto grande.
- Enviando: "Avisando a sua família…". Enviado: "Avisamos Ana e João." (só quem recebe alertas) e "Fechar". Sem envio: "Ainda não conseguimos avisar a sua família." e "Tentar de novo".
- Não fecha sozinha e nenhum erro tira o idoso dela (D43).

### 4. Tela inicial do idoso (quando abre o app)

- Saudação + estado de hoje ("Você já deu bom dia às 8:12 ✓" ou botão **Dar bom dia** dentro da janela).
- Última reação da família.
- Botão secundário: **Hoje estou com a família / viajando** (modo folga).
- Nada de configurações visíveis: ficam atrás de "Ajustes (para o familiar)" com confirmação.

## Telas do familiar (v1)

1. **Painel:** um cartão por idoso com estado de hoje (✅ ⏳ 🟡 🆘 ⚠️), hora da resposta, saúde do celular (último sinal, bateria, permissões).
2. **Alertas:** lista com ação "Estou cuidando disso" e "Ligar".
3. **Reagir:** emojis rápidos + mensagem curta (80 caracteres).
4. **Horário e folga:** ver a hora em que o idoso acorda e a troca marcada; pausar por período.
5. **Pessoas:** convidar membros; ligar/desligar alertas por membro.
6. **Instalação:** gerar código de pareamento; ver checklist de permissões do celular do idoso.

## Textos (tom de voz)

- Carinhoso, adulto, sem infantilizar ("Bom dia, Maria!", nunca "Vovozinha").
- Nunca culpa nem cobrança ("Você esqueceu!" ❌ → nenhum texto para o idoso quando não responde).
- Para a família: direto e calmo ("Maria ainda não deu bom dia", nunca "ALERTA DE EMERGÊNCIA").
- Com o idoso (D22): nenhum texto cobra, dá ordem ou faz o idoso se sentir vigiado, preso ou controlado (nunca "Seu bom dia será às…"). Os textos confirmam o que ele escolheu.

## Checklist de acessibilidade (telas do idoso)

- [ ] Alvos de toque ≥ 140 dp de altura nos botões de resposta; ≥ 56 dp em qualquer outro botão
- [ ] Contraste de texto ≥ 4,5:1 (ideal 7:1)
- [ ] Fonte mínima 24 sp; respeita a escala de fonte do sistema sem quebrar o layout
- [ ] Ícone + texto em todos os botões; cor nunca é a única pista
- [ ] Uma ação principal por tela
- [ ] Feedback visual + tátil + sonoro na confirmação
- [ ] Funciona com TalkBack (confirmação por toque duplo)
- [ ] Nenhum gesto além de tocar e segurar (sem pinça, sem arrastar)
- [ ] Nenhum tempo-limite que expulse o idoso de uma tela enquanto ele lê (exceto a tela pós-👍)
