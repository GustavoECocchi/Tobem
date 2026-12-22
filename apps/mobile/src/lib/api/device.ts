// Endpoints do celular do idoso. A API fala snake_case; o app, camelCase. A conversão fica aqui.
import { createApiClient, requireBody } from './client';

export type Pronoun = 'she' | 'he' | null;

export type PairInput = {
  code: string;
  platform?: 'android' | 'ios';
  model?: string;
  osVersion?: string;
  appVersion?: string;
  pushToken?: string;
};

export type PairResult = {
  deviceId: string;
  deviceToken: string;
  elder: { id: string; displayName: string };
  familyNames: string[];
  consentRequired: boolean;
  termsVersion: string;
};

export type ConsentInput = { termsVersion: string; textHash: string; acceptedAt: Date };

export type Schedule = {
  id: string;
  kind: string;
  title: string;
  localTime: string;
  daysOfWeek: number[];
  validFrom: string;
  validUntil: string | null;
};

/** D43: quem é a família do idoso, para mostrar os nomes e ligar. */
export type FamilyContact = { name: string; phone: string | null; receivesAlerts: boolean };

export type AnswerInput = {
  clientEventId: string;
  scheduleId: string;
  localDate: string;
  answer: 'ok' | 'not_ok';
  answeredAt: Date;
  source: 'alarm' | 'early' | 'app';
};

export type DeviceSchedule = {
  family: FamilyContact[];
  elder: { displayName: string; timezone: string };
  params: { retryIntervalMin: number; maxDeviceRetries: number; earlyWindowMin: number };
  schedules: Schedule[];
  pauses: { id: string; startsAt: string; endsAt: string }[];
  answered: { scheduleId: string; localDate: string; status: 'answered_ok' | 'answered_not_ok' }[];
};

export type WakeTimeResult = {
  id: string;
  localTime: string;
  daysOfWeek: number[];
  validFrom: string;
  changed: boolean;
  /** D41: a hora do bom dia de hoje, ou `null` se hoje não há. */
  todayTime: string | null;
};

type PairDto = {
  device_id: string;
  device_token: string;
  elder: { id: string; display_name: string };
  family_names: string[];
  consent_required: boolean;
  terms_version: string;
};

type ScheduleDto = {
  family: { name: string; phone: string | null; receives_alerts: boolean }[];
  elder: { display_name: string; timezone: string };
  params: { retry_interval_min: number; max_device_retries: number; early_window_min: number };
  schedules: {
    id: string;
    kind: string;
    title: string;
    local_time: string;
    days_of_week: number[];
    valid_from: string;
    valid_until: string | null;
  }[];
  pauses: { id: string; starts_at: string; ends_at: string }[];
  answered: { schedule_id: string; local_date: string; status: 'answered_ok' | 'answered_not_ok' }[];
};

type WakeTimeDto = {
  id: string;
  local_time: string;
  days_of_week: number[];
  valid_from: string;
  changed: boolean;
  today_time: string | null;
};

export type DeviceApiOptions = {
  baseUrl: string;
  getToken: () => Promise<string | null>;
};

export function createDeviceApi({ baseUrl, getToken }: DeviceApiOptions) {
  const anonymous = createApiClient({ baseUrl, getAuthorization: async () => null });
  const authenticated = createApiClient({
    baseUrl,
    getAuthorization: async () => {
      const token = await getToken();
      return token === null ? null : `Device ${token}`;
    },
  });

  return {
    // O pareamento nunca leva o token antigo, mesmo que ainda haja um salvo.
    async pair(input: PairInput): Promise<PairResult> {
      const dto = requireBody(
        await anonymous.request<PairDto>('POST', '/device/pair', {
          code: input.code,
          platform: input.platform,
          model: input.model,
          os_version: input.osVersion,
          app_version: input.appVersion,
          push_token: input.pushToken,
        }),
      );
      return {
        deviceId: dto.device_id,
        deviceToken: dto.device_token,
        elder: { id: dto.elder.id, displayName: dto.elder.display_name },
        familyNames: dto.family_names,
        consentRequired: dto.consent_required,
        termsVersion: dto.terms_version,
      };
    },

    async registerConsent(input: ConsentInput): Promise<void> {
      await authenticated.request('POST', '/device/consent', {
        terms_version: input.termsVersion,
        text_hash: input.textHash,
        accepted_at: input.acceptedAt.toISOString(),
      });
    },

    /** D38: o idoso diz não ao termo ou para de usar. */
    async leave(): Promise<void> {
      await authenticated.request('POST', '/device/leave');
    },

    /** Idempotente pelo `clientEventId`: reenviar o mesmo evento não duplica resposta nem aviso. */
    async sendAnswer(input: AnswerInput): Promise<void> {
      await authenticated.request('POST', '/device/answers', {
        client_event_id: input.clientEventId,
        schedule_id: input.scheduleId,
        local_date: input.localDate,
        answer: input.answer,
        answered_at: input.answeredAt.toISOString(),
        source: input.source,
        attempt: 1,
      });
    },

    async getSchedule(): Promise<DeviceSchedule> {
      const dto = requireBody(await authenticated.request<ScheduleDto>('GET', '/device/schedule'));
      return {
        family: dto.family.map((member) => ({
          name: member.name,
          phone: member.phone,
          receivesAlerts: member.receives_alerts,
        })),
        elder: { displayName: dto.elder.display_name, timezone: dto.elder.timezone },
        params: {
          retryIntervalMin: dto.params.retry_interval_min,
          maxDeviceRetries: dto.params.max_device_retries,
          earlyWindowMin: dto.params.early_window_min,
        },
        schedules: dto.schedules.map((schedule) => ({
          id: schedule.id,
          kind: schedule.kind,
          title: schedule.title,
          localTime: schedule.local_time,
          daysOfWeek: schedule.days_of_week,
          validFrom: schedule.valid_from,
          validUntil: schedule.valid_until,
        })),
        pauses: dto.pauses.map((pause) => ({ id: pause.id, startsAt: pause.starts_at, endsAt: pause.ends_at })),
        answered: dto.answered.map((item) => ({
          scheduleId: item.schedule_id,
          localDate: item.local_date,
          status: item.status,
        })),
      };
    },

    async setPronoun(pronoun: Pronoun): Promise<void> {
      await authenticated.request('PATCH', '/device/elder', { pronoun });
    },

    async setWakeTime(localTime: string): Promise<WakeTimeResult> {
      const dto = requireBody(
        await authenticated.request<WakeTimeDto>('PUT', '/device/checkin-schedule', { local_time: localTime }),
      );
      return {
        id: dto.id,
        localTime: dto.local_time,
        daysOfWeek: dto.days_of_week,
        validFrom: dto.valid_from,
        changed: dto.changed,
        todayTime: dto.today_time,
      };
    },
  };
}
