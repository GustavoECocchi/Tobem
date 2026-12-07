# 10 — Plano de execução

Estimativas supondo ~10 h/semana.

| Fase | Duração | Entrega | Só avança se… |
|---|---|---|---|
| 0. Teste com usuário real (sem código) | 2 semanas | Diário de uso | ≥ 80% de respostas na 2ª semana sem cobrança |
| 1. Spike técnico Android | 1 semana | Protótipo descartável + relatório | Todos os cenários críticos passam |
| 2. Esqueleto funcional | 2–3 semanas | Fluxo completo de ponta a ponta, feio mas funcionando | Critérios de pronto abaixo |
| 3. Completar a v1 | 3–4 semanas | Reações, folga, resposta antecipada, instalação guiada, verificação diária | Requisitos do doc 02 atendidos |
| 4. Beta fechado | 4 semanas (inclui os 14 dias exigidos pela Play) | 15–20 famílias | Metas do doc 01 |
| 5. Lançamento + cobrança | — | Produção na Play, plano pago | — |

## Fase 0: teste com um usuário real (sem código)

**Objetivo:** descobrir se o hábito pega antes de escrever código.

**Montagem:**
- No celular do pai/mãe: um alarme comum, todo dia no horário combinado, com o nome "Mandar bom dia 👍".
- Combinado: quando tocar, ele manda 👍 no WhatsApp (ou 👎 se não estiver bem).
- Se não chegar nada em 30 min, você liga (simulando o alerta).

**Diário (anotar todo dia):**

| Data | Respondeu? | A que horas? | Precisou ligar? | O que ele comentou | Como você se sentiu |
|---|---|---|---|---|---|

**Perguntas ao final das 2 semanas (para ele):**
1. Em algum dia isso foi chato? Quando?
2. O horário foi bom? Mudaria?
3. Você gostou quando eu respondia de volta?
4. Teve algum dia que você não quis responder? Por quê?
5. Se o celular tocasse isso sozinho, com um botão grande, ajudaria ou atrapalharia?

**Perguntas para você:** você ficou mais tranquilo? Quantas vezes teria ligado sem isso?

## Fase 1: spike técnico Android

**Objetivo:** provar que o alarme com o botão de segurar funciona num celular real. Código descartável, numa branch separada.

**Aparelhos:** um Android de entrada de fabricante agressivo com bateria (Xiaomi/Redmi ou Samsung Galaxy A) e, se possível, um segundo de outra marca.

**Escopo do protótipo:** app Expo com módulo nativo mínimo que agenda um `setAlarmClock`, abre a tela de resposta em tela cheia com o `HoldButton` e faz POST para um endpoint de teste que só grava o horário.

| # | Cenário | Como testar | Passa se… |
|---|---|---|---|
| 1 | Tela bloqueada, celular em uso recente | agendar para +2 min, bloquear | toca e mostra a tela em ≤ 3 s |
| 2 | Doze profundo | agendar para +6 h, celular parado fora da tomada | toca no horário (± 1 min) |
| 3 | Reinício | agendar, reiniciar o celular, não abrir o app | toca no horário |
| 4 | Economia de bateria ligada | idem 1 | toca no horário |
| 5 | Modo silencioso / Não perturbe | idem 1 | toca e mostra a tela (som conforme volume de alarme) |
| 6 | App fechado nos recentes | fechar o app e esperar | toca no horário |
| 7 | Segurar sobre a tela bloqueada | segurar 👍 | confirma sem pedir desbloqueio |
| 8 | Soltar antes | soltar com 0,5 s | não envia; mostra a dica |
| 9 | Botão físico durante o alarme | apertar o liga/desliga | evento "sem resposta" registrado; nova tentativa agendada |
| 10 | Sem internet | modo avião, responder, voltar | resposta chega ao servidor ao reconectar |
| 11 | Permissão de tela cheia desligada | desligar em Ajustes | app detecta e reporta |
| 12 | Latência | medir 👍 → servidor | ≤ 5 s com 4G/Wi-Fi |

**Entrega:** um `docs/spike-report.md` com o resultado de cada cenário por aparelho, problemas encontrados e decisões (tela RN ou Activity nativa, tipo de foreground service, fila local).

## Fase 2: esqueleto funcional (critérios de pronto)

Fluxo mínimo de ponta a ponta, sem polimento:

- [ ] Familiar faz login, cria o idoso e gera o código
- [ ] Celular do idoso pareia, aceita o consentimento e baixa a agenda
- [ ] Alarme toca no horário com o `HoldButton`
- [ ] 👍 grava `answered_ok`; 👎 grava `answered_not_ok` e dispara push para a família
- [ ] Sem resposta: tenta de novo no celular; o worker marca `no_answer` e dispara push
- [ ] Painel da família mostra o estado de hoje
- [ ] Migrações Alembic e testes do serviço de ocorrências (incluindo idempotência e resposta atrasada)
- [ ] Função de horário com casos de teste compartilhados passando em TS e Python

## Fase 3: completar a v1

Ordem sugerida (cada item = um commit ou PR):
1. Fila local persistente + reenvio
2. Resposta antecipada + cancelamento do alarme do dia
3. Modo folga (idoso e família)
4. Reações (envio, exibição pós-👍 e na tela inicial)
5. Checklist de permissões completa + alarme de teste
6. Heartbeat + alertas `permission_lost` e `device_silent`
7. Reconhecimento de alerta ("Estou cuidando disso")
8. Convite de membros
9. Revisão de acessibilidade (checklist do doc 04) com 2–3 idosos reais
10. Termos, política de privacidade e textos finais

## Fase 4: beta fechado

- 15–20 famílias (mínimo de 12 testadores ativos por 14 dias contínuos para liberar a produção na Play).
- Métricas acompanhadas semanalmente: % respondidos, alarmes falsos por família, tempo médio de resposta, permissões perdidas, famílias ativas.
- Entrevista curta com 5 famílias na semana 2 e na semana 4.
- No fim: perguntar pela intenção de pagar com preço visível (hipótese: R$ 19,90/mês, pago pelo familiar).

## Critérios para desistir ou mudar de rumo

Ver a tabela do doc 01. Resumo: se, mesmo com o produto funcionando, menos de 70% dos check-ins forem respondidos ou menos de 40% das famílias continuarem no mês 2, pare e reavalie antes de investir mais.
