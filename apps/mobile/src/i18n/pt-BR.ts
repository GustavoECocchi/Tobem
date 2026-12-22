// Todo texto da interface fica aqui. Os textos de cada tela entram junto com ela.
export const ptBR = {
  common: {
    retry: 'Tentar de novo',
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
  // Telas ainda provisórias.
  screens: {
    onboarding: 'Bem-vindo ao Tobem',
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
