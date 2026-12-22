# 00 — MVP do Tobem

> O menor produto que prova a promessa: **o filho recebe um aviso quando o pai não responde o bom dia**, sem precisar ligar.
> Tudo o que não ajuda a provar isso fica fora (seção 4).

## 1. Objetivo e hipótese

**Hipótese:** um alarme diário com um botão grande de "estou bem" faz o idoso responder todo dia e deixa o familiar mais tranquilo, a ponto de ele pagar por isso.

**O MVP está pronto quando** uma família consegue, sozinha e sem ajuda sua: instalar, conectar os dois celulares, receber o aviso certo no dia certo e continuar usando por 14 dias.

**Quem testa primeiro:** o seu pai (etapa 1 do `docs/12`), depois 3 a 5 famílias conhecidas, depois o beta de 15–20.

## 2. O que entra (e onde está especificado)

| # | Funcionalidade | Detalhe em | Estado no repositório |
|---|---|---|---|
| 1 | Familiar cria perfil e cadastra o idoso (nome e fuso); a hora do bom dia é o idoso quem escolhe (D21) | docs/02 RF-01..05, docs/07 | API pronta e testada |
| 2 | Código de 6 dígitos para conectar o celular do idoso (sem senha para ele) | docs/02, docs/07 `/device/pair` | API pronta e testada |
| 3 | Idoso aceita o termo de consentimento | docs/09 | API pronta e testada |
| 4 | Alarme no horário combinado, abre a tela de resposta | docs/08 | **App: a fazer** (ver 6) |
| 5 | Botão de **segurar** ~1 s: 👍 Estou bem / 👎 Não estou bem | docs/04 `HoldButton` | **App: a fazer** |
| 6 | 👎 avisa a família na hora (push) | docs/03 | API pronta e testada |
| 7 | Sem resposta: tocar de novo (+10 min, até 2×) e, no prazo (+35 min), avisar a família | docs/03 | Servidor pronto; re-toque no app a fazer |
| 8 | Painel da família com o estado de hoje (✅ ⏳ ⚠️) e histórico de 30 dias | docs/04 | API pronta; **telas a fazer** |
| 9 | O idoso escolhe e muda a hora do bom dia pelo próprio celular; a família vê a hora e a troca marcada (agenda versionada, D21) | docs/06 | API pronta e testada |
| 10 | Folga (viagem, hospital): ninguém é cobrado nesse período | docs/02 | API pronta e testada |
| 11 | Reação da família (❤️ + frase de até 80 letras) que o idoso vê depois do 👍 | docs/01 princípio de reciprocidade | API pronta; telas a fazer |
| 12 | Sinal de saúde do celular (permissões, bateria) com alerta de "perdeu permissão" e "celular sem sinal" | docs/08 | API e worker prontos |
| 13 | "Estou cuidando disso" (um familiar assume o alerta e os outros são avisados) | docs/03 | API pronta e testada |
| 14 | Resposta funciona sem internet e é enviada depois (fila local, sem duplicar) | docs/05 | API idempotente pronta; **fila no app a fazer** |

## 3. Telas do MVP

**Idoso (Android)**
1. **Escolha de perfil** e **código de conexão** (6 dígitos).
2. **Termo de consentimento** (texto de `docs/09`, botão grande "Concordo"), a **saída** ("Não quero" ou "Parar de usar", com uma confirmação e a despedida, D38) e a tela **celular desconectado** (D40).
3. **Início:** "Seu bom dia é às 09:00", mensagem de reação da família, botão pequeno "Hoje é folga".
4. **Resposta (a tela do alarme):** dois botões enormes de segurar, 👍 verde "Estou bem" e 👎 vermelho "Não estou bem", cada um com ícone, texto e cor. Animação de luz enchendo enquanto segura.
5. **Depois do 👍:** "Bom dia enviado ✓" + reação da família. **Depois do 👎:** "Avisamos Ana e João" + botões "Ligar para Ana" e "Ligar 192".

**Família**
6. **Entrada** (login) e **cadastro do idoso** (nome).
7. **Painel:** cartão do idoso com o estado de hoje, última vez que o celular deu sinal e bateria.
8. **Detalhe do idoso:** histórico, gerar código de conexão, ver a hora em que ele acorda e a troca marcada, criar folga, enviar reação.
9. **Alertas:** lista com "Estou cuidando disso" e botão de ligar.

Textos exatos e tom de voz: `docs/04`. Todo texto fica em `src/i18n/pt-BR.ts`.

## 4. O que NÃO entra no MVP

| Fica de fora | Quando |
|---|---|
| iOS | Depois de validar no Android (decisão D02) |
| Remédios, exames, múltiplos horários por dia | v2 / v3 |
| Alerta por WhatsApp | v1.1 |
| Convite de outros familiares por e-mail | Etapa 4 do roadmap (a API já aceita vários membros) |
| Cobrança e assinatura | Etapas 5 e 6 do roadmap (`docs/12`) |
| Streaks, ranking, pontos | Nunca (princípio: sem culpa) |
| Travar o celular do idoso | Nunca (decisão D04) |
| Detecção de queda, localização, saúde | Fora de escopo (decisão D01) |

## 5. Regras que o MVP precisa respeitar

1. **O servidor decide.** Quem avisa a família é sempre o servidor, nunca o celular (D05).
2. **Nunca travar o celular.** Se o idoso sair sem responder, o app só toca de novo (D04).
3. **Segurar para responder**, igual para 👍 e 👎 (D03).
4. **Tempos padrão:** bom dia 09:00; re-toque a cada 10 min, no máximo 2 vezes; prazo do servidor 35 min; resposta antecipada até 3 h antes; celular "sem sinal" após 26 h.
5. **Toda escrita do celular é idempotente** (`client_event_id`): reenviar não duplica nada.
6. **Horários em UTC no banco**; a hora local do idoso vem do fuso dele. O cálculo é o mesmo no app e na API (casos compartilhados em `packages/shared/fixtures`).
7. **Agenda nunca é editada**: encerra-se a versão antiga e cria-se uma nova.
8. **Dados sensíveis:** termo aceito pelo próprio idoso antes de qualquer envio (`docs/09`).

## 6. Atalhos aceitos no MVP (e quando sair deles)

| Atalho | Por que é aceitável | Sai quando |
|---|---|---|
| Login da família em modo dev (`Bearer dev:<uuid>`) | Deixa testar sem configurar o Supabase | Antes de qualquer teste com outra família: ligar o Supabase Auth (já suportado na API) |
| Alarme feito com notificação local do Expo, antes do módulo nativo | Valida o fluxo todo sem escrever Kotlin | Etapa 2 do roadmap (spike): módulo `setAlarmClock` + tela cheia |
| Banco SQLite em desenvolvimento | Zero instalação | Antes do beta: Postgres/Supabase |
| Alertas só no log (`TOBEM_PUSH_ENABLED=false`) | Evita configurar push no começo | Quando for testar com dois celulares reais |

> **Importante:** com notificação local comum o alarme pode não tocar em Doze, com economia de bateria ou depois de reiniciar o celular. Por isso o MVP **não vale como produto** para outra família até o spike de `docs/10` passar. Para o teste com o seu pai, é suficiente.

## 7. Ordem de construção do app (um PR por item)

A API já está pronta e testada (PRs 0, 0b, 0c, 0d e 0e da API; o 0e é a saída do idoso, D38). O que falta é o app Expo, em PRs pequenos (um assunto, até ~400 linhas escritas, testes verdes e app abrindo ao fim), nesta ordem. O número do item é o do PR:

1. **PR 1:** projeto Expo + expo-router + estrutura de pastas do `docs/05` (development build, D26).
2. **PR 2:** cliente HTTP (família e dispositivo), armazenamento seguro do token, `i18n/pt-BR.ts`.
3. **PR 3a:** escolha de perfil e conexão por código. **PR 3b:** termo, sair e celular desconectado. **PR 3c:** questionário (pronome e hora em que acorda, RF-09).
4. **PR 4:** `HoldButton` (segurar 1 s, tolerância a tremor, luz enchendo, vibração, leitor de tela) com testes.
5. **PR 5:** tela de resposta + envio do 👍/👎 com `client_event_id`.
6. **PR 6:** sincronizar agenda (`ETag`), calcular o próximo alarme (`packages/shared/occurrence-time.ts`), agendar a notificação local, tela inicial, folga e troca da hora pelo idoso.
7. **PR 7:** re-toque (+10 min, até 2×) quando sair sem responder e resposta antecipada.
8. **PR 8:** fila local de respostas e eventos, com reenvio.
9. **PR 9a:** família: entrada, cadastro do idoso, painel e push token. **PR 9b:** família: detalhe do idoso (estado de hoje, histórico, código, hora e troca marcada, folga).
10. **PR 10:** reações (envio pela família, exibição pelo idoso) e alertas.
11. **PR 11:** heartbeat diário (permissões e bateria), aviso de "bateria acabando", prazo de "celular sem sinal" escolhido pela família e quedas de conexão no painel (D30).
12. **PR 12:** login real com Supabase Auth.
13. **PR 13:** "Opa!" espontâneo (D28).

### Lacunas já alocadas

- **PR 3a:** `/device/pair` devolve os nomes da família (o termo do `docs/09` cita "Ana e João").
- **PR 3c:** o app sabe que precisa perguntar a hora quando `GET /device/schedule` devolve `schedules: []`; no questionário o idoso pode voltar e corrigir a hora (a API já trata, D24); o botão de enviar fica desabilitado enquanto o `PUT /device/checkin-schedule` não volta; a lista de telas do idoso no §3 ganha a tela do questionário.
- **PR 5:** `GET /device/schedule` devolve nome e telefone da família (para "Ligar para Ana" funcionar sem internet).
- **PR 6:** o app agenda cada versão da agenda só nas datas entre `valid_from` e `valid_until` (o celular recebe a versão de hoje e a de amanhã, D20).
- **PR 6:** a troca da hora pelo idoso exige internet, e o app só reagenda o alarme com o `valid_from` que o servidor devolveu, para o celular e o servidor não discordarem do dia em que a troca começa.
- **PR 6:** o texto da tela inicial do idoso ("Seu bom dia é às 09:00", §3) pede o cuidado da D22: perguntar ao usuário o texto antes de implementar.
- **PR 6:** `localDateOf` do `packages/shared` depende de o `Intl` do Hermes formatar `en-CA` como AAAA-MM-DD; validar no aparelho ou trocar por `formatToParts`.
- **PR 7:** a API recusa ajuste de re-toque em que intervalo × repetições + 5 min passe do prazo do servidor (hoje dá para configurar 30 min × 5 com prazo de 35 min; o `PATCH` aceita os campos um a um, então a validação é no serviço, contra os valores atuais).
- **PR 9b:** tela de ajustes em que a família escolhe o intervalo e o número de repetições do re-toque.
- **PR 10:** tela de alertas com "Estou cuidando disso".
- **Fora do MVP:** push de sincronização do servidor (o app sincroniza ao abrir e periodicamente).

## 8. Definição de pronto do MVP

- [ ] Fluxo completo entre dois celulares reais: família cadastra, idoso conecta, alarme toca, 👍 aparece como ✅ no painel.
- [ ] 👎 gera push na família em até 10 s.
- [ ] Sem resposta: re-toque duas vezes e, aos 35 min, push "não respondeu" com último sinal e bateria.
- [ ] Resposta dada sem internet chega ao servidor ao reconectar, sem duplicar.
- [ ] Mudar o horário não altera o histórico.
- [ ] Testes: `make api-test`, `make shared-test` e `make mobile-test` passando.
- [ ] Uma semana de uso real no celular do seu pai, com o diário do `docs/10`.

## 9. Como medir se o MVP funcionou

| Métrica | Meta | Se ficar abaixo |
|---|---|---|
| Check-ins respondidos | ≥ 85% | Rever horário, tamanho do botão e lembrete |
| Alarmes falsos (família avisada sem necessidade) | ≤ 1 por semana | Rever re-toques e prazo |
| Idoso que desistiu no mês 1 | < 20% | Entrevistar o idoso, não só o filho |
| Familiar diz que ficou mais tranquilo | Sim, em ≥ 4 de 5 | Rever a promessa |

## 10. Como começar no Cursor

1. Abra a pasta do repositório.
2. Leia nesta ordem: `README.md` → `docs/01` → este documento → `docs/04` (botão) → `docs/05` (arquitetura).
3. Backend: `make api-install`, `make api-migrate`, `make api` e, em outro terminal, `make worker`. Documentação interativa em `http://localhost:8000/docs`.
4. Testes: `make api-test`, `make shared-test`, `make mobile-test` e `make mobile-typecheck`. O app precisa de `npm install` na raiz do repositório (workspaces, D25).
5. Para o app, siga a seção 7 do começo. Registre qualquer decisão nova no `docs/11-decisoes.md`. Antes de abrir o app, copie `apps/mobile/.env.example` para `apps/mobile/.env`.
