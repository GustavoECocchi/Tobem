// Respostas do `GET /device/schedule`, como a API manda.
export const emptySchedule = {
  elder: { display_name: 'Maria', timezone: 'America/Sao_Paulo' },
  params: { retry_interval_min: 10, max_device_retries: 2, early_window_min: 180 },
  schedules: [] as object[],
  pauses: [] as object[],
  answered: [] as object[],
  family: [] as object[],
};

/** O idoso já respondeu o questionário. */
export const schedule = {
  ...emptySchedule,
  schedules: [
    {
      id: 's1',
      kind: 'checkin',
      title: 'Bom dia',
      local_time: '07:00',
      days_of_week: [0, 1, 2, 3, 4, 5, 6],
      valid_from: '2026-12-22',
      valid_until: null,
    },
  ],
};
