// SecureStore em memória para os testes das telas.
export const items = new Map<string, string>();

export const getItemAsync = jest.fn(async (key: string) => items.get(key) ?? null);
export const setItemAsync = jest.fn(async (key: string, value: string) => void items.set(key, value));
export const deleteItemAsync = jest.fn(async (key: string) => void items.delete(key));
