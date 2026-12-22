# 08 — Plataformas e permissões

**A v1 é só Android.** O iOS fica para depois porque lá o alarme não pode ter o botão de segurar (ver abaixo).

## Android

### Como o alarme funciona

| Peça | Como |
|---|---|
| Agendar | `AlarmManager.setAlarmClock()`: horário exato, funciona em modo Doze, mostra o ícone de despertador |
| Disparar | `BroadcastReceiver` → notificação com `fullScreenIntent` → tela de resposta sobre a tela de bloqueio (`showWhenLocked`, `turnScreenOn`) |
| Som | áudio com `USAGE_ALARM` (respeita o volume de alarme, toca no silencioso) |
| Sobreviver a reinício | receiver de `BOOT_COMPLETED`, `TIME_SET`, `TIMEZONE_CHANGED` → reagenda o próximo alarme |
| Nova tentativa | ao sair sem responder → agenda `setAlarmClock` para +`retry_interval_min` |

### Permissões

| Permissão | Tipo | Como obter | Crítica? |
|---|---|---|---|
| `POST_NOTIFICATIONS` (Android 13+) | runtime | diálogo do sistema na checklist | ✅ |
| `USE_EXACT_ALARM` | normal, concedida na instalação para apps de alarme/agenda | declarar no manifesto e justificar na Play Console como app de alarme | ✅ |
| `USE_FULL_SCREEN_INTENT` | no Android 14+, a Play revoga para apps que não sejam de chamada/alarme; o usuário pode desligar em "Acesso especial" | verificar com `NotificationManager.canUseFullScreenIntent()`; se negado, abrir `ACTION_MANAGE_APP_USE_FULL_SCREEN_INTENT` | ✅ |
| `RECEIVE_BOOT_COMPLETED` | normal | manifesto | ✅ |
| `VIBRATE`, `WAKE_LOCK` | normal | manifesto | — |
| `INTERNET` | normal | manifesto | ✅ |
| Otimização de bateria | — | **não** declarar `REQUEST_IGNORE_BATTERY_OPTIMIZATIONS` (a Play restringe); abrir `ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS` e guiar o usuário | ⚠️ recomendado |
| Início automático (Xiaomi, Samsung, Motorola etc.) | depende do fabricante | tela de ajuda por fabricante (referência: dontkillmyapp.com) | ⚠️ recomendado |

> **Permissões do template do Expo:** as que ele traz sem uso ficam bloqueadas em `android.blockedPermissions` (`SYSTEM_ALERT_WINDOW`, `READ_EXTERNAL_STORAGE`, `WRITE_EXTERNAL_STORAGE`). O manifesto de debug ainda declara `SYSTEM_ALERT_WINDOW` para as ferramentas de desenvolvimento; o de release não. O teste `apps/mobile/__tests__/android-permissions.test.ts` só aceita permissões desta tabela (D33). `USE_BIOMETRIC` e `USE_FINGERPRINT`, trazidas pelo `androidx.biometric` do `expo-secure-store`, também ficam bloqueadas. O teste só vê o manifesto principal: quem instalar uma biblioteca nativa confere também as permissões do manifesto dela e das dependências Android.

> **Regra da Play:** só pedir permissões necessárias à função principal anunciada, explicar antes de pedir e respeitar a recusa sem manipular o usuário. Se o idoso recusar algo, o app continua funcionando no modo possível e a família é informada.

### Checklist da instalação (RF-06)

Cada item verifica o estado real, abre a tela certa e mostra ✅/⚠️:

1. Notificações permitidas
2. Alarme exato disponível (`AlarmManager.canScheduleExactAlarms()`)
3. Alarme em tela cheia permitido (`canUseFullScreenIntent()`)
4. Volume de alarme acima de zero (aviso, não bloqueio)
5. Bateria sem restrição para o app (recomendado)
6. Início automático liberado (só em fabricantes conhecidos por matar apps)
7. Teste real: "Vamos tocar um alarme de teste em 10 segundos", com o idoso bloqueando a tela

### Verificação diária (heartbeat)

Coletado em trabalho periódico (`WorkManager`, ~1x/dia), a cada alarme e ao abrir o app. Payload no doc 07. Permissões críticas: notificações, alarme exato, tela cheia.

### Publicação na Play

- Conta de desenvolvedor: taxa única de US$ 25.
- Contas **pessoais** criadas depois de 13/11/2023 precisam de **teste fechado com pelo menos 12 testadores por 14 dias seguidos** antes de pedir acesso à produção. As famílias do beta cumprem esse papel; recrute 15–20 para ter folga.
- Preencher declaração de app de alarme (exact alarm / full-screen intent) e o formulário de Segurança dos dados.

### A validar no spike (doc 10)

- [ ] Alarme toca com o celular parado há 6 h+ (Doze profundo)
- [ ] Alarme toca após reiniciar o celular
- [ ] Alarme toca com economia de bateria ligada
- [ ] Comportamento em Xiaomi (MIUI/HyperOS) e Samsung (One UI)
- [ ] Tela de resposta aparece sobre a tela bloqueada, e em quanto tempo
- [ ] `HoldButton` funciona sobre a tela bloqueada sem pedir desbloqueio
- [ ] Tipo de foreground service (se necessário para o som) aceito pela política
- [ ] Tempo entre o 👍 e o registro no servidor

## iOS (fase posterior)

| Ponto | Situação |
|---|---|
| Alarme de terceiros | AlarmKit, **só iOS 26+**; toca mesmo no silencioso e no modo Foco |
| Botões do alarme | desenhados pelo sistema; só toque (sem segurar, sem animação própria). Permite um botão secundário com ação própria (App Intent) |
| Botão de segurar | só dentro do app → provavelmente exige desbloquear (Face ID/código): **2–3 passos** em vez de 1 |
| Botões físicos | qualquer botão físico para o alarme → tratar como "sem resposta" |
| App protegido por senha/Face ID | alarmes do AlarmKit falham em silêncio → avisar na instalação |
| Maturidade | desenvolvedores relatam bugs (ações dos botões que não disparam em aparelho real, atrasos, alarme sem tela no "Não perturbe") |
| iOS < 26 | sem alarme de verdade; só notificação sensível ao tempo (não toca no silencioso) |

Desenho provável no iOS: alarme do AlarmKit com botão "Responder" (abre o app na tela de resposta com o `HoldButton`). Como o servidor já trata qualquer falha como "sem resposta", a lógica de negócio não muda; muda só a experiência.
