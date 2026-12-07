# CLAUDE.md

Contexto para o Claude Code. A documentação completa está em `docs/`. **Leia o doc relevante antes de implementar.**

## O projeto

"Tobem" (nome escolhido, ver D15 em docs/11; a pasta do repo continua estou-bem): alarme diário de bom dia para idosos que moram sozinhos. O idoso **segura** 👍/👎; a família é avisada se ele disser que não está bem ou se não responder. v1 = só check-in, só Android.

## Stack

- `apps/mobile`: Expo + React Native + TypeScript + expo-router; módulo nativo de alarme em Kotlin (`modules/alarm`)
- `apps/api`: FastAPI + SQLModel + Alembic + Postgres (Supabase); worker Python separado
- `packages/shared`: função de cálculo do horário da ocorrência (TS, espelhada em Python) + casos de teste compartilhados

## Regras invioláveis

1. **O servidor é a fonte da verdade.** Só o worker decide `no_answer` e alerta a família. Nunca dependa do celular para avisar que falhou.
2. **Nunca travar o celular do idoso.** Sem modo quiosque, sem serviço de acessibilidade, sem sobreposição que impeça sair.
3. **Escritas do dispositivo são idempotentes** (`client_event_id`, `(schedule_id, local_date)`).
4. **Tudo em UTC no banco**; agenda em hora local + `elders.timezone`.
5. **Agenda versionada:** não dar `UPDATE` em horário/dias/payload de `schedules`; encerrar e criar nova.
6. **Não adicionar escopo da v2/v3** (remédios, exames, iOS) sem pedido explícito.
7. **Permissões:** não declarar `REQUEST_IGNORE_BATTERY_OPTIMIZATIONS`; respeitar a recusa do usuário.

## Convenções

- Código e identificadores em inglês; textos da interface em português do Brasil, centralizados em `apps/mobile/src/i18n/pt-BR.ts`.
- Telas do idoso seguem o checklist de acessibilidade do `docs/04-ux-acessibilidade.md`.
- Backend: um arquivo de modelo por agregado em `app/models/`; regras de negócio em `app/services/`, nunca nas rotas.
- Toda mudança de esquema via migração Alembic.
- Testes obrigatórios para: serviço de ocorrências (transições, idempotência, resposta atrasada), worker (rodar duas vezes não duplica nada) e função de horário (casos compartilhados).
- Ao tomar uma decisão de arquitetura, registre em `docs/11-decisoes.md`.
- Commits pequenos, um por unidade de trabalho com sentido.

## Forma de trabalhar

- Esqueleto funcional primeiro: fazer o fluxo inteiro funcionar de forma simples antes de deixar qualquer parte robusta.
- Na dúvida sobre comportamento de produto, consulte `docs/02-requisitos-v1.md` e `docs/03-fluxos.md`; se não estiver lá, pergunte antes de inventar.
- Fase atual e próximos passos: `docs/10-plano-de-execucao.md`.

## Fluxo entre agentes

- Opus revisa e valida; Sonnet executa.
- `PROMPT.md` (raiz, fora do git) é o arquivo de handoff. O Opus escreve ali o prompt do próximo PR; o Sonnet lê e executa.
- Sonnet: ao terminar cada PR, substitui o conteúdo do `PROMPT.md` pelo relatório do PR (o que mudou, testes, decisões, desvios) e também o mostra na resposta, para o Opus validar.
- Opus: valida o PR contra o relatório e o código. Se houver erros, escreve no `PROMPT.md` um prompt de correção; se estiver tudo certo, escreve o prompt do próximo PR.
- Um PR por vez: só execute o que está no `PROMPT.md`.
