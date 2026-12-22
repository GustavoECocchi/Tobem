# 09 — Privacidade e segurança

> Este documento organiza o que o produto precisa cumprir. Não substitui a orientação de um advogado especializado em LGPD antes do lançamento pago.

## Quem é o titular dos dados

O **idoso** é o titular dos dados de check-in (horários, respostas, sinal do celular). O familiar é quem configura e paga, mas o consentimento para compartilhar esses dados com a família tem que vir do idoso, no celular dele.

## Que dados coletamos (v1)

| Dado | De quem | Para quê |
|---|---|---|
| Nome de exibição, fuso | idoso (cadastrado pelo familiar) | personalizar e calcular horários |
| Horário do check-in, respostas 👍/👎, horários | idoso | função principal |
| Modelo do celular, versões, bateria, estado das permissões, último sinal | celular do idoso | garantir que o alarme funciona e contextualizar alertas |
| Nome, e-mail, telefone, token de push | familiar | conta e alertas; o nome e o telefone também vão para o celular do idoso, para ele poder ligar (D43) |
| Reações (emoji + até 80 caracteres) | familiar | reciprocidade |

**Não coletamos na v1:** localização, contatos, conteúdo de outros apps, áudio, câmera.

## Dado de saúde?

- O 👎 "não estou bem" é um autorrelato sobre o bem-estar. Por cautela, **trate desde a v1 como potencialmente sensível**: consentimento específico e destacado, acesso restrito aos membros da família.
- A **v2 (remédios)** é claramente dado de saúde, um dado pessoal sensível pela LGPD: exigirá um novo consentimento específico do idoso antes de ativar.

## Consentimento do idoso (RF-05)

- Tela própria, no celular do idoso, linguagem simples, letra grande:
  > "Todo dia, na hora que você escolher, vou te dar bom dia.
  >
  > Quando você responder, **Ana e João** vão saber se você está bem. Se você não responder, a sua família recebe um aviso.
  >
  > A sua família também vai ver se o celular está ligado e com bateria.
  >
  > O Tobem é uma escolha sua. Se um dia você não quiser mais, é só dizer por aqui, e a sua família fica sabendo."
- O texto e a versão (`TERMS_VERSION`) ficam em `apps/mobile/src/i18n/pt-BR.ts` (D39). O hash é o SHA-256 dos parágrafos exibidos, unidos por uma linha em branco.
- Botões: **Concordo** / **Não quero**. "Não quero" abre a confirmação "Quer ficar sem o Tobem?"; confirmada, o celular é desconectado e a família é avisada (D38).
- Registrar em `consents`: versão do texto, hash do texto exibido, dispositivo e data.
- Mudou o texto de forma relevante (ex.: entrou a v2) → pedir de novo.

## Direitos do titular

- O idoso pode **parar**, pelo próprio celular (`POST /device/leave`, D38), o que revoga o dispositivo e avisa a família; dizer não ao termo faz o mesmo.
- O familiar admin pode **excluir** o idoso e todos os dados.
- Exportação de dados sob pedido (v1: manual, via suporte).

## Retenção (proposta)

| Dado | Retenção |
|---|---|
| `device_events` | 90 dias |
| `occurrences`, `alerts`, `reactions` | 24 meses ou até a exclusão da conta |
| `consents` | enquanto a conta existir + prazo legal |
| Códigos de pareamento | apagar 7 dias após expirar |

## Termos de uso: pontos obrigatórios

- **Não é um serviço de emergência.** O app avisa a família; não chama socorro nem garante resposta de ninguém.
- Depende do celular estar ligado, com bateria, internet e permissões ativas.
- Em emergência, ligue 192 (SAMU) ou 193 (Bombeiros). Isso também aparece na tela pós-👎.

## Segurança técnica

- Banco acessado **só pelo backend**. Não usar a chave anônima do Supabase para tabelas; desligar o acesso direto às tabelas pela API de dados do Supabase (ou bloquear com RLS negando tudo).
- Chave de serviço do Supabase só em variável de ambiente do backend.
- Token do dispositivo: 256 bits aleatórios, mostrado uma única vez, guardado com hash (SHA-256) no banco e no `SecureStore` do celular.
- Códigos de pareamento: 6 dígitos, 15 min, uso único, limite de tentativas por IP/dispositivo (ex.: 5 por 10 min).
- Toda rota da família verifica a participação em `elder_members`; ações de configuração exigem `role = 'admin'`.
- HTTPS obrigatório; logs sem dados pessoais desnecessários (não logar mensagens das reações).
- Formulário de Segurança dos dados da Play preenchido de acordo com esta tabela.
