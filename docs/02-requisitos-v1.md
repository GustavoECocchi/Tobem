# 02 — Requisitos da v1

Convenções: **RF** = requisito funcional, **RNF** = não funcional. Cada RF tem critérios de aceite (CA) verificáveis.

## Instalação e pareamento

**RF-01 — Escolha de perfil.** Ao abrir pela primeira vez, o app pergunta: "Quem vai usar este celular?" → *Sou o familiar* / *Este celular é de quem vai receber o bom dia*.
- CA: o perfil fica salvo; o app abre direto no perfil escolhido nas próximas vezes; trocar de perfil exige confirmação do familiar admin.

**RF-02 — Cadastro do familiar.** O familiar entra com e-mail (código de uso único) e informa seu nome.

**RF-03 — Cadastro do idoso.** O familiar cria o idoso com nome de exibição e fuso horário (padrão `America/Sao_Paulo`); **sem horário**: a hora do bom dia é o idoso quem escolhe (D21).

**RF-04 — Pareamento do celular do idoso.** O familiar gera um código de 6 dígitos (e QR code) válido por 15 minutos; no celular do idoso, digita ou lê o código.
- CA: o idoso nunca cria conta nem senha; o código só pode ser usado uma vez; cada idoso tem no máximo 1 dispositivo ativo (parear um novo revoga o anterior).

**RF-05 — Consentimento do idoso.** Após o pareamento, o celular do idoso mostra uma tela simples explicando o que será compartilhado com a família e pede o aceite do próprio idoso.
- CA: sem aceite, o app não agenda alarmes; o aceite é registrado com versão do texto e data (ver doc 09).
- CA: o primeiro aceite deixa o celular pronto: a família recebe "O celular de {nome} está pronto ✅" e o bom dia começa no próximo horário; antes disso nada é cobrado (D19).
- CA: o idoso pode dizer não ao termo ou parar em qualquer dia, pelo próprio celular; o celular é desconectado, nada mais é cobrado e a família recebe um só aviso (D38).

**RF-06 — Checklist de permissões.** Ainda no celular do idoso, uma checklist guia cada permissão necessária (ver doc 08) e só termina quando tudo estiver verde ou quando o familiar escolher "continuar mesmo assim".
- CA: cada item mostra estado (✅/⚠️) em tempo real; itens que dependem de tela do sistema abrem a tela certa e explicam o que tocar; o familiar é informado de qualquer item pendente.

**RF-07 — Treino do botão.** O idoso pratica segurar o 👍 duas vezes antes de concluir a instalação.

**RF-08 — Convidar outros familiares.** O admin convida outros membros (irmãos etc.) por e-mail; cada membro escolhe se recebe alertas.

**RF-09 — Questionário do idoso.** Depois do termo (RF-05), o celular pergunta ao idoso (1) como a família deve se referir a ele nos avisos: "ela", "ele" ou só o nome (D23); e (2) a que horas ele costuma acordar. O bom dia é nessa hora, todos os dias. Vale hoje se a hora ainda não passou; senão, a partir de amanhã (D21). Enquanto não houve nenhum bom dia, corrigir a hora segue a mesma regra (D24).
- CA: a família é avisada ("Hoje a Maria vai acordar às 7h30").
- CA: repetir a mesma hora não muda nada nem avisa de novo.
- CA: corrigir a hora antes do primeiro bom dia vale hoje se a nova hora ainda não passou (D24).
- CA: o app nunca deduz o gênero pelo nome.

## Check-in diário

**RF-10 — Alarme no horário.** No horário configurado, o celular do idoso toca um alarme em tela cheia (inclusive com a tela bloqueada) mostrando a tela de resposta.
- CA: toca mesmo com o celular parado há horas, após reinicialização e com o modo silencioso ativo (dentro dos limites do sistema, a validar no spike).

**RF-11 — Responder segurando.** O idoso responde segurando 👍 *Estou bem* ou 👎 *Não estou bem* por ~1 s (especificação no doc 04).
- CA: toque rápido não conta; soltar antes do fim não envia nada e mostra a dica "Segure até acender"; a resposta é enviada ao servidor e, sem internet, fica na fila e é reenviada.

**RF-12 — Insistência sem prisão.** Se o alarme for fechado ou ignorado sem resposta, ele toca de novo após 10 min, até 2 vezes (configurável).
- CA: o celular nunca fica travado; qualquer saída sem resposta (fechar, botão físico, abrir outro app) conta como "sem resposta" para fins de nova tentativa.

**RF-13 — Resposta antecipada.** Dentro da janela (padrão: 3 h antes do horário), a tela inicial do idoso mostra o botão "Dar bom dia". Respondendo antes, o alarme do dia é cancelado.

**RF-14 — Modo folga.** O idoso pode tocar "Hoje estou com a família / viajando" para pausar o check-in até o fim do dia; o familiar pode pausar por um período.
- CA: dias pausados não geram alerta; a família vê que está em folga.

**RF-15 — Depois do 👍.** A tela confirma "Bom dia enviado ✓" e mostra a reação mais recente da família, se houver.

**RF-16 — Depois do 👎.** A tela confirma "Avisamos [nomes]" e oferece botões grandes "Ligar para [familiar]" e "Ligar 192 (SAMU)".

## Família

**RF-20 — Painel.** O familiar vê, para cada idoso, o estado de hoje: ✅ respondeu (com hora), ⏳ aguardando, 🟡 em folga, 🆘 não está bem, ⚠️ sem resposta, aguardando o celular (sem celular pronto: ainda não conectou, não aceitou o termo ou foi desconectado; D19); e a saúde do dispositivo (último sinal, bateria, permissões).
- CA: o 🆘 do dia, de qualquer versão da agenda, continua no card mesmo sem celular pronto; sem celular pronto, ✅ e ⚠️ de hoje também continuam visíveis (D17, D19).

**RF-21 — Alerta "não está bem".** Ao receber 👎, o servidor notifica imediatamente todos os membros com alertas ativos.
- CA: chega em até 60 s quando o celular do idoso tem internet; a notificação tem ação "Ligar".
- CA: o 👎 avisa em qualquer situação (dia de folga, celular com uma agenda desatualizada, depois de um 👍), e nenhuma resposta do idoso é recusada (D17).

**RF-22 — Alerta "sem resposta".** Se não houver resposta até o prazo (padrão: horário + 35 min), o servidor avisa todos os membros com alertas ativos.
- CA: o alerta diz há quanto tempo o celular deu o último sinal e o nível de bateria informado.

**RF-23 — Reconhecer alerta.** Qualquer membro pode tocar "Estou cuidando disso"; os outros veem quem assumiu.

**RF-24 — Resposta atrasada.** Se a resposta chegar depois do alerta (ex.: sem internet), a família recebe "Maria respondeu 👍. Recebido às 9:41. O bom dia chegou com atraso." A hora é a do servidor, no fuso do idoso (D18).

**RF-25 — Reagir.** O familiar envia ❤️/👏/☀️ e uma mensagem de até 80 caracteres; o idoso vê na tela pós-👍 e na tela inicial.

**RF-26 — Configurar horário.** O idoso muda a hora em que acorda pelo próprio celular; a mudança vale a partir do dia seguinte e o bom dia de hoje não muda (D20). Antes do primeiro bom dia, vale o RF-09 (D24). A família não muda o horário (D21): vê a hora de hoje e a troca marcada e é avisada.
- CA: o painel mostra o horário de hoje e a mudança marcada para amanhã.

**RF-33 — Aviso do bom dia.** Todo 👍 avisa a família, no canal "avisos" (prioridade normal): "Maria deu bom dia 👍. Às 9:02.", com a hora em que o servidor recebeu a resposta, no fuso do idoso, nunca a do celular (D18).


## Saúde do dispositivo

**RF-30 — Sinal diário.** O celular do idoso envia ao servidor, pelo menos 1x por dia e a cada alarme, o estado das permissões, bateria, versão do app e do sistema.

**RF-31 — Alerta de permissão perdida.** Se uma permissão crítica cair, a família recebe: "O alarme da [nome] pode não tocar: [permissão] foi desligada. Ajude a reativar."

**RF-32 — Alerta de dispositivo em silêncio.** Sem nenhum sinal do celular há mais de 26 h, a família recebe aviso (no máximo 1 por dia).

## Requisitos não funcionais

| ID | Requisito |
|---|---|
| RNF-01 | **Confiabilidade:** a decisão de alertar a família é sempre do servidor; o worker é idempotente e tolera reinício. |
| RNF-02 | **Offline:** respostas e eventos do idoso ficam em fila local e são reenviados; operações são idempotentes. |
| RNF-03 | **Bateria:** nada de serviço rodando o tempo todo; usar alarmes do sistema e trabalho periódico. |
| RNF-04 | **Acessibilidade:** seguir o checklist do doc 04 em todas as telas do idoso. |
| RNF-05 | **Privacidade:** coletar o mínimo; sem localização na v1; consentimento do idoso registrado (doc 09). |
| RNF-06 | **Fuso horário:** tudo armazenado em UTC; horários de agenda em hora local do idoso + fuso. |
| RNF-07 | **Idioma:** interface em português do Brasil; código e identificadores em inglês. |
| RNF-08 | **Observabilidade:** todos os eventos do dispositivo são registrados em `device_events` para depuração. |
