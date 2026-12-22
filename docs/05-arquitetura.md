# 05 — Arquitetura

## Visão geral

```mermaid
flowchart LR
    subgraph Idoso["Celular do idoso (Android)"]
        AN[Módulo nativo de alarme<br/>Kotlin: setAlarmClock + tela cheia]
        RNI[Telas do idoso<br/>React Native]
        Q[(Fila local<br/>respostas e eventos)]
    end
    subgraph Familia["Celular do familiar"]
        RNF[Telas da família<br/>React Native]
    end
    subgraph Servidor
        API[FastAPI]
        WK[Worker<br/>a cada 60 s]
        DB[(Postgres<br/>Supabase)]
        AUTH[Supabase Auth<br/>só familiares]
    end
    PUSH[Expo Push / FCM]

    AN --> RNI
    RNI --> Q --> API
    RNF --> API
    RNF -. login .-> AUTH
    API --> DB
    WK --> DB
    WK --> PUSH
    API --> PUSH
    PUSH --> RNF
    PUSH -. push de sincronização .-> RNI
```

## Stack

| Camada | Tecnologia | Observações |
|---|---|---|
| App | Expo (React Native) + TypeScript + expo-router | Um app, dois perfis (Idoso / Família) |
| Alarme | Expo Module nativo em Kotlin (Android) | `AlarmManager.setAlarmClock` + notificação de tela cheia; Swift/AlarmKit no futuro |
| Gestos/animação | react-native-gesture-handler, react-native-reanimated, expo-haptics | `HoldButton` |
| Armazenamento local | expo-secure-store (token), SQLite ou MMKV (fila) | Fila precisa sobreviver a reinício |
| Push | expo-notifications + Expo Push API (FCM por baixo) | Canal Android "alertas" de importância alta |
| API | FastAPI + SQLModel + Alembic | Python 3.12+ |
| Worker | Processo Python separado (mesmo código da API) | Loop de 60 s; idempotente; `SELECT … FOR UPDATE SKIP LOCKED` |
| Banco | Postgres (Supabase) | Acessado **só** pelo backend; nenhuma tabela exposta ao app |
| Auth familiar | Supabase Auth (e-mail com código) | O backend valida o JWT |
| Auth dispositivo | Token aleatório emitido no pareamento | Guardado com hash no banco |

## Responsabilidades: quem é dono do quê

| Responsabilidade | Celular do idoso | Servidor |
|---|---|---|
| Fazer o alarme tocar na hora | ✅ (alarme local, funciona offline) | — |
| Tocar de novo se não respondeu | ✅ (até `max_device_retries`) | — |
| Decidir que a família deve ser avisada | ❌ nunca | ✅ sempre |
| Saber qual é a agenda | cópia local (sincronizada) | ✅ fonte da verdade |
| Registrar respostas | envia (com fila) | ✅ grava e aplica as regras |
| Detectar permissão perdida | coleta e envia | ✅ compara e alerta |
| Detectar celular em silêncio | — | ✅ pela ausência de sinal |

## Agendamento de alarmes no celular

- O app agenda **apenas o próximo alarme** com `setAlarmClock` e reagenda após cada disparo, resposta, mudança de agenda, folga, `BOOT_COMPLETED`, `TIME_SET` e `TIMEZONE_CHANGED`.
- O `due_at` é calculado pela função compartilhada (`packages/shared`), igual à do servidor.
- O disparo do alarme abre a tela de resposta sobre a tela de bloqueio (detalhes e pontos a validar no doc 08).

## Worker (a cada 60 s)

1. **Materializar:** para cada agenda ativa, cria ocorrências de hoje e amanhã (hora local do idoso) com `INSERT … ON CONFLICT DO NOTHING`; dias de folga → `skipped`. Só para idoso com celular pronto, e nunca com `due_at` anterior ao "pronto desde" (D19).
2. **Escalar:** seleciona `pending` com `deadline_at < now()` (`FOR UPDATE SKIP LOCKED`), muda para `no_answer` e cria alertas para os membros. Se a agenda não vale mais na data ou não havia celular pronto no `due_at`, cancela a ocorrência sem alerta (D19).
3. **Celular em silêncio:** dispositivos com `last_seen_at < now() − 26h` sem alerta `device_silent` nas últimas 24 h → alerta.
4. **Enviar alertas pendentes:** alertas com `sent_at IS NULL` → Expo Push; registra erro e tenta de novo com backoff.

Todas as etapas precisam ser seguras para rodar duas vezes (dois workers ou reinício).

## Estrutura de pastas

```
apps/mobile/
├── app/                         # expo-router
│   ├── _layout.tsx
│   ├── onboarding/              # escolha de perfil, pareamento, consentimento, permissões, treino
│   ├── elder/                   # telas do idoso: home, response (alarme), after-ok, after-not-ok (D32)
│   └── family/                  # painel, alertas, reagir, horário, pessoas, instalação
├── src/
│   ├── components/HoldButton/   # componente + testes
│   ├── features/
│   │   ├── checkin/             # lógica de resposta, fila, resposta antecipada
│   │   ├── schedule/            # sincronização e agendamento do próximo alarme
│   │   ├── health/              # coleta de permissões/bateria e heartbeat
│   │   └── family/              # chamadas da API da família
│   ├── lib/api/                 # cliente HTTP (device e family)
│   ├── lib/storage/             # sessão do dispositivo (D34) e perfil da família (D36) no SecureStore
│   ├── lib/queue/               # fila persistente com retry
│   ├── theme.ts                 # cores e tamanhos (contraste ≥ 7:1)
│   └── i18n/pt-BR.ts            # todos os textos da interface
└── modules/alarm/               # Expo Module nativo
    ├── android/                 # Kotlin: AlarmScheduler, AlarmReceiver, BootReceiver, PermissionsStatus
    ├── ios/                     # (futuro) Swift: AlarmKit
    └── index.ts                 # API JS: scheduleNext(), cancel(), getPermissionsStatus(), openSettings(kind)

apps/api/
├── app/
│   ├── main.py
│   ├── core/                    # config, segurança (JWT Supabase, token de dispositivo), db
│   ├── models/                  # SQLModel: um arquivo por agregado
│   ├── schemas/                 # Pydantic de entrada/saída
│   ├── api/
│   │   ├── family/              # rotas autenticadas por JWT
│   │   └── device/              # rotas autenticadas por token de dispositivo
│   ├── services/                # occurrences, escalation, alerts, pairing, health
│   └── worker.py                # loop do worker
├── alembic/
└── tests/

packages/shared/
└── occurrence-time.ts           # função de cálculo do due_at (espelhada em Python: app/services/occurrence_time.py)
```

> A função de horário existe em TypeScript e em Python. Mantenha uma bateria de **casos de teste compartilhados** (JSON em `packages/shared/fixtures/`) que os dois lados devem passar.

## Decisões em aberto (resolver no spike)

- A tela de resposta sobre a tela de bloqueio será a própria `MainActivity` do React Native (com `showWhenLocked`/`turnScreenOn` e deep link para `/response`) ou uma `Activity` nativa leve? Critério: tempo até a tela aparecer e confiabilidade com o celular bloqueado.
- Tipo de *foreground service* (se houver) para tocar o som do alarme de forma compatível com a política da Play.
- Fila local: SQLite (expo-sqlite) ou MMKV.
