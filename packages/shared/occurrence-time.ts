/**
 * Cálculo do horário do check-in.
 *
 * ESPELHADO em apps/api/app/services/occurrence_time.py. Os dois lados precisam passar
 * os mesmos casos de ./fixtures/occurrence-time.json.
 *
 * Regra para horários ambíguos ou inexistentes (horário de verão): vale o deslocamento
 * (offset) de ANTES da transição. Na prática: horário inexistente vai para o primeiro
 * instante válido depois; horário repetido vale a primeira ocorrência.
 *
 * Usa Intl.DateTimeFormat com timeZone. Validar no Hermes (Android) durante o spike.
 */

const DAY_MS = 24 * 60 * 60 * 1000;

/** Deslocamento do fuso em minutos para um instante (positivo = a leste de UTC). */
export function offsetMinutes(utcMs: number, timeZone: string): number {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone,
    hourCycle: 'h23',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  }).formatToParts(new Date(utcMs));
  const get = (type: string) => Number(parts.find((p) => p.type === type)!.value);
  const asUtc = Date.UTC(get('year'), get('month') - 1, get('day'), get('hour'), get('minute'), get('second'));
  return Math.round((asUtc - Math.floor(utcMs / 1000) * 1000) / 60000);
}

/** Instante UTC (ms) de "localDate localTime" no fuso informado. localDate = AAAA-MM-DD, localTime = HH:MM. */
export function computeDueAtMs(localDate: string, localTime: string, timeZone: string): number {
  const [y, mo, d] = localDate.split('-').map(Number);
  const [h, mi] = localTime.split(':').map(Number);
  const wall = Date.UTC(y, mo - 1, d, h, mi);
  const offBefore = offsetMinutes(wall - DAY_MS, timeZone);
  const offAfter = offsetMinutes(wall + DAY_MS, timeZone);
  const first = wall - offBefore * 60000;
  const second = wall - offAfter * 60000;
  if (offsetMinutes(first, timeZone) === offBefore) return first;
  if (offsetMinutes(second, timeZone) === offAfter) return second;
  return first; // horário inexistente: usa o offset de antes da transição
}

export function computeDueAt(localDate: string, localTime: string, timeZone: string): Date {
  return new Date(computeDueAtMs(localDate, localTime, timeZone));
}

/** Data local (AAAA-MM-DD) de um instante no fuso informado. */
export function localDateOf(instant: Date, timeZone: string): string {
  // Por partes, como `offsetMinutes`: não depende de como o Hermes formata cada idioma.
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(instant);
  const get = (type: string) => parts.find((p) => p.type === type)!.value;
  return `${get('year')}-${get('month')}-${get('day')}`;
}

function addDays(localDate: string, days: number): string {
  const [y, m, d] = localDate.split('-').map(Number);
  return new Date(Date.UTC(y, m - 1, d + days)).toISOString().slice(0, 10);
}

/** Dia da semana com domingo = 0 (igual ao servidor). */
export function sun0(localDate: string): number {
  const [y, m, d] = localDate.split('-').map(Number);
  return new Date(Date.UTC(y, m - 1, d)).getUTCDay();
}

export type ScheduleLike = {
  id: string;
  local_time: string; // HH:MM
  days_of_week: number[];
  valid_from: string; // AAAA-MM-DD
  valid_until: string | null;
};

export type PauseLike = { starts_at: string; ends_at: string };

export type NextAlarm = { scheduleId: string; localDate: string; dueAt: Date };

/**
 * Próximo alarme depois de `now`, ignorando dias fora da agenda, dias já respondidos e folgas.
 * O celular agenda SOMENTE este alarme e o recalcula a cada evento.
 */
export function nextAlarm(
  schedules: ScheduleLike[],
  timeZone: string,
  now: Date,
  opts: {
    pauses?: PauseLike[];
    answered?: { schedule_id: string; local_date: string }[];
    horizonDays?: number;
  } = {},
): NextAlarm | null {
  const pauses = opts.pauses ?? [];
  const answered = new Set((opts.answered ?? []).map((a) => `${a.schedule_id}|${a.local_date}`));
  const today = localDateOf(now, timeZone);
  let best: NextAlarm | null = null;
  for (let i = 0; i <= (opts.horizonDays ?? 8); i++) {
    const day = addDays(today, i);
    for (const s of schedules) {
      if (day < s.valid_from || (s.valid_until !== null && day > s.valid_until)) continue;
      if (!s.days_of_week.includes(sun0(day))) continue;
      if (answered.has(`${s.id}|${day}`)) continue;
      const due = computeDueAt(day, s.local_time, timeZone);
      if (due.getTime() <= now.getTime()) continue;
      const paused = pauses.some((p) => due >= new Date(p.starts_at) && due < new Date(p.ends_at));
      if (paused) continue;
      if (best === null || due < best.dueAt) best = { scheduleId: s.id, localDate: day, dueAt: due };
    }
    if (best !== null) break; // já achou no dia mais cedo possível
  }
  return best;
}
