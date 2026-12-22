export const ImpactFeedbackStyle = { Light: 'light' } as const;
export const NotificationFeedbackType = { Success: 'success' } as const;
export const impactAsync = jest.fn(async (_style: string) => {});
export const notificationAsync = jest.fn(async (_type: string) => {});
