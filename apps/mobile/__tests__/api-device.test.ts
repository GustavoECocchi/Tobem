import { createDeviceApi } from '@/lib/api/device';

let fetchMock: jest.Mock;

function answer(body: unknown, status = 200) {
  fetchMock.mockResolvedValue({ ok: true, status, text: async () => (body === null ? '' : JSON.stringify(body)) });
}

beforeEach(() => {
  fetchMock = jest.fn();
  global.fetch = fetchMock as unknown as typeof fetch;
});

const api = () => createDeviceApi({ baseUrl: 'http://api.test', getToken: async () => 'segredo' });

function sent() {
  const [url, init] = fetchMock.mock.calls[0];
  return {
    url,
    method: init.method,
    authorization: init.headers.Authorization,
    body: init.body === undefined ? undefined : JSON.parse(init.body),
  };
}

test('pair não manda Authorization mesmo com token disponível', async () => {
  answer({
    device_id: 'd1',
    device_token: 't1',
    elder: { id: 'e1', display_name: 'Maria' },
    family_names: ['Ana', 'João'],
    consent_required: true,
    terms_version: '2026-12-01',
  });

  const result = await api().pair({
    code: '482913',
    platform: 'android',
    model: 'SM-A145M',
    osVersion: '14',
    appVersion: '0.1.0',
    pushToken: 'push',
  });

  expect(sent()).toEqual({
    url: 'http://api.test/v1/device/pair',
    method: 'POST',
    authorization: undefined,
    body: {
      code: '482913',
      platform: 'android',
      model: 'SM-A145M',
      os_version: '14',
      app_version: '0.1.0',
      push_token: 'push',
    },
  });
  expect(result).toEqual({
    deviceId: 'd1',
    deviceToken: 't1',
    elder: { id: 'e1', displayName: 'Maria' },
    familyNames: ['Ana', 'João'],
    consentRequired: true,
    termsVersion: '2026-12-01',
  });
});

test('registerConsent manda o corpo em snake_case com o Device token', async () => {
  answer(null, 204);

  await api().registerConsent({
    termsVersion: '2026-12-01',
    textHash: 'abcdef12',
    acceptedAt: new Date('2026-12-21T12:00:00Z'),
  });

  expect(sent()).toEqual({
    url: 'http://api.test/v1/device/consent',
    method: 'POST',
    authorization: 'Device segredo',
    body: { terms_version: '2026-12-01', text_hash: 'abcdef12', accepted_at: '2026-12-21T12:00:00.000Z' },
  });
});

test.each([
  ['she' as const],
  [null],
])('setPronoun(%s) manda o campo no corpo', async (pronoun) => {
  answer({ pronoun });

  await api().setPronoun(pronoun);

  expect(sent()).toMatchObject({ url: 'http://api.test/v1/device/elder', method: 'PATCH' });
  expect(fetchMock.mock.calls[0][1].body).toBe(JSON.stringify({ pronoun }));
});

test('setWakeTime manda só local_time e converte a resposta', async () => {
  answer({ id: 's1', local_time: '07:30', days_of_week: [0, 1], valid_from: '2026-12-22', changed: true, today_time: null });

  const result = await api().setWakeTime('07:30');

  expect(sent()).toEqual({
    url: 'http://api.test/v1/device/checkin-schedule',
    method: 'PUT',
    authorization: 'Device segredo',
    body: { local_time: '07:30' },
  });
  expect(result).toEqual({ id: 's1', localTime: '07:30', daysOfWeek: [0, 1], validFrom: '2026-12-22', changed: true, todayTime: null });
});

const scheduleDto = {
  elder: { display_name: 'Maria', timezone: 'America/Sao_Paulo' },
  params: { retry_interval_min: 10, max_device_retries: 2, early_window_min: 180 },
  schedules: [] as object[],
  pauses: [] as object[],
  answered: [] as object[],
  family: [] as object[],
};

test('getSchedule antes de o idoso escolher a hora vem com schedules vazio', async () => {
  answer(scheduleDto);

  const result = await api().getSchedule();

  expect(sent()).toEqual({
    url: 'http://api.test/v1/device/schedule',
    method: 'GET',
    authorization: 'Device segredo',
    body: undefined,
  });
  expect(result).toEqual({
    elder: { displayName: 'Maria', timezone: 'America/Sao_Paulo' },
    params: { retryIntervalMin: 10, maxDeviceRetries: 2, earlyWindowMin: 180 },
    schedules: [],
    pauses: [],
    answered: [],
    family: [],
  });
});

test('getSchedule converte as duas versões da D20, folgas e respondidos', async () => {
  const version = { kind: 'checkin', title: 'Bom dia', days_of_week: [0, 1, 2, 3, 4, 5, 6] };
  answer({
    ...scheduleDto,
    schedules: [
      { ...version, id: 's1', local_time: '09:00', valid_from: '2026-12-01', valid_until: '2026-12-21' },
      { ...version, id: 's2', local_time: '08:30', valid_from: '2026-12-22', valid_until: null },
    ],
    pauses: [{ id: 'p1', starts_at: '2026-12-24T00:00:00Z', ends_at: '2026-12-26T00:00:00Z' }],
    answered: [{ schedule_id: 's1', local_date: '2026-12-21', status: 'answered_ok' }],
  });

  const result = await api().getSchedule();

  expect(result.schedules).toEqual([
    {
      id: 's1',
      kind: 'checkin',
      title: 'Bom dia',
      localTime: '09:00',
      daysOfWeek: [0, 1, 2, 3, 4, 5, 6],
      validFrom: '2026-12-01',
      validUntil: '2026-12-21',
    },
    {
      id: 's2',
      kind: 'checkin',
      title: 'Bom dia',
      localTime: '08:30',
      daysOfWeek: [0, 1, 2, 3, 4, 5, 6],
      validFrom: '2026-12-22',
      validUntil: null,
    },
  ]);
  expect(result.pauses).toEqual([{ id: 'p1', startsAt: '2026-12-24T00:00:00Z', endsAt: '2026-12-26T00:00:00Z' }]);
  expect(result.answered).toEqual([{ scheduleId: 's1', localDate: '2026-12-21', status: 'answered_ok' }]);
});

test('leave é um POST sem corpo, com o Device token', async () => {
  answer(null, 204);

  await api().leave();

  expect(sent()).toEqual({
    url: 'http://api.test/v1/device/leave',
    method: 'POST',
    authorization: 'Device segredo',
    body: undefined,
  });
});

test('getSchedule traz os contatos da família', async () => {
  answer({ ...scheduleDto, family: [{ name: 'Ana', phone: '+5511999', receives_alerts: false }] });

  const result = await api().getSchedule();

  expect(result.family).toEqual([{ name: 'Ana', phone: '+5511999', receivesAlerts: false }]);
});

test('sendAnswer manda o evento em snake_case, com attempt 1', async () => {
  answer({ occurrence_id: 'o1', status: 'answered_ok', late: false, latest_reaction: null });

  await api().sendAnswer({
    clientEventId: 'c1',
    scheduleId: 's1',
    localDate: '2026-12-22',
    answer: 'ok',
    answeredAt: new Date('2026-12-22T10:00:00Z'),
    source: 'app',
  });

  expect(sent()).toEqual({
    url: 'http://api.test/v1/device/answers',
    method: 'POST',
    authorization: 'Device segredo',
    body: {
      client_event_id: 'c1',
      schedule_id: 's1',
      local_date: '2026-12-22',
      answer: 'ok',
      answered_at: '2026-12-22T10:00:00.000Z',
      source: 'app',
      attempt: 1,
    },
  });
});
