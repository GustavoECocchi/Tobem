/** Versão do texto do termo (`ptBR.terms`); o servidor usa o mesmo padrão em `terms_version`. */
export const TERMS_VERSION = '2026-12-21';

// Todo texto da interface fica aqui. Os textos de cada tela entram junto com ela.
export const ptBR = {
  common: {
    retry: 'Tentar de novo',
    and: 'e',
  },
  onboarding: {
    title: 'Quem vai usar este celular?',
    family: 'Sou o familiar',
    elder: 'Este celular é de quem vai receber o bom dia',
  },
  pairing: {
    title: 'Digite o código que a sua família recebeu no aplicativo',
    codeLabel: 'Código de 6 números',
    connect: 'Conectar',
    connecting: 'Conectando…',
    back: 'Voltar',
  },
  family: {
    backToChoice: 'Voltar à escolha',
  },
  elder: {
    stop: 'Parar de usar o Tobem',
    goodMorning: 'Dar bom dia',
  },
  // O aceite registra o SHA-256 destes parágrafos: mudou o texto, mude a TERMS_VERSION (D39).
  terms: {
    title: 'Antes de começar',
    greeting: 'Todo dia, na hora que você escolher, vou te dar bom dia.',
    answers: (who: string) =>
      `Quando você responder, ${who} saber se você está bem. Se você não responder, a sua família recebe um aviso.`,
    family: 'a sua família vai',
    one: (name: string) => `${name} vai`,
    many: (names: string) => `${names} vão`,
    device: 'A sua família também vai ver se o celular está ligado e com bateria.',
    choice:
      'O Tobem é uma escolha sua. Se um dia você não quiser mais, é só dizer por aqui, e a sua família fica sabendo.',
    accept: 'Concordo',
    refuse: 'Não quero',
  },
  leave: {
    title: 'Quer ficar sem o Tobem?',
    text: 'O bom dia não vai tocar, e a sua família vai ser avisada.',
    confirm: 'Não quero usar',
    back: 'Voltar',
  },
  goodbye: {
    text: 'Tudo bem. A sua família vai ser avisada. Se um dia quiser voltar, peça um código novo a ela.',
    start: 'Voltar ao início',
  },
  disconnected: {
    text: 'Este celular foi desconectado. Para voltar, peça um código novo à sua família.',
    newCode: 'Digitar um código novo',
  },
  pronoun: {
    title: 'Como você prefere que a gente fale de você para a sua família?',
    she: 'Ela',
    he: 'Ele',
    name: (name: string) => `Só o meu nome: ${name}`,
  },
  wakeTime: {
    title: 'A que horas você costuma acordar?',
    text: 'Todo dia, nessa hora, vou te dar bom dia.',
    hourEarlier: '1 hora antes',
    hourLater: '1 hora depois',
    quarterEarlier: '15 minutos antes',
    quarterLater: '15 minutos depois',
    confirm: 'É essa a hora',
    back: 'Voltar',
    dawn: 'da madrugada',
    morning: 'da manhã',
    afternoon: 'da tarde',
    night: 'da noite',
  },
  wakeTimeSaved: {
    title: (time: string) => `Anotado: você acorda às ${time}.`,
    today: 'O bom dia começa hoje.',
    tomorrow: 'O bom dia começa amanhã.',
    stillToday: (time: string) => `Hoje o bom dia ainda é às ${time}. A nova hora vale a partir de amanhã.`,
    next: 'Continuar',
    change: 'Mudar a hora',
  },
  checkin: {
    ok: 'Estou bem',
    not_ok: 'Não estou bem',
    hold: '(segure)',
    holdLonger: 'Segure até acender',
    screenReaderHint: 'Toque duas vezes para enviar',
  },
  answer: {
    title: (name: string) => `Bom dia, ${name}! ☀️`,
  },
  // Depois de responder. O app nunca diz que avisou antes de o servidor confirmar (D43).
  afterOk: {
    sending: 'Enviando o seu bom dia…',
    sent: 'Bom dia enviado ✓',
    failed: 'O seu bom dia ainda não foi enviado.',
    done: 'Pronto',
  },
  afterNotOk: {
    sending: 'Avisando a sua família…',
    sent: (names: string) => `Avisamos ${names}.`,
    sentFamily: 'Avisamos a sua família.',
    failed: 'Ainda não conseguimos avisar a sua família.',
    help: 'Se precisar de ajuda agora, ligue:',
    call: (name: string) => `Ligar para ${name}`,
    samu: 'Ligar 192 (SAMU)',
    close: 'Fechar',
  },
  // Telas ainda provisórias.
  screens: {
    elder: 'Tela do idoso',
    family: 'Tela da família',
  },
  // Um texto por código de erro da API, mais os do próprio app (tom do docs/04 e D22).
  errors: {
    pairing_code_invalid: 'Esse código não conferiu. Olhe os números e tente de novo.',
    pairing_code_expired: 'Esse código venceu. Peça um código novo à sua família.',
    pairing_code_used: 'Esse código já foi usado. Peça um código novo à sua família.',
    device_revoked: 'Este celular foi desconectado. Para voltar, peça um código novo à sua família.',
    unauthorized: 'Precisamos confirmar o seu acesso de novo.',
    forbidden: 'Só quem criou este cadastro pode fazer isso.',
    not_found: 'Não encontramos essa informação. Feche o app, abra de novo e tente outra vez.',
    consent_required: 'Para começar, falta aceitar o termo.',
    validation_error: 'Alguma informação não foi aceita. Confira e tente de novo.',
    network: 'Não conseguimos conectar. Confira a internet e tente de novo.',
    timeout: 'A conexão está demorando. Tente de novo daqui a pouco.',
    unknown: 'Algo não funcionou. Tente de novo daqui a pouco.',
  },
} as const;
