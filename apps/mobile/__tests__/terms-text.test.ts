import { termsParagraphs } from '@/features/consent/terms';

jest.mock('expo-crypto', () => require('../test-utils/expo-crypto'));

test.each([
  [['Ana'], 'Ana vai saber'],
  [['Ana', 'João'], 'Ana e João vão saber'],
  [['Ana', 'João', 'Rita'], 'Ana, João e Rita vão saber'],
  [[], 'a sua família vai saber'],
])('com os nomes %j o texto diz "%s"', (names, expected) => {
  expect(termsParagraphs(names)[1]).toContain(`Quando você responder, ${expected} se você está bem.`);
});
