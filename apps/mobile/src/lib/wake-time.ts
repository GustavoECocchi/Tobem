// A hora em que o idoso acorda, sempre como "HH:MM" (o formato da API).
import { ptBR } from '@/i18n/pt-BR';

const DAY = 24 * 60;

export const isTime = (value: unknown): value is string =>
  typeof value === 'string' && /^([01]\d|2[0-3]):[0-5]\d$/.test(value);

const hourOf = (time: string) => Number(time.slice(0, 2));
const minuteOf = (time: string) => Number(time.slice(3, 5));
const pad = (n: number) => String(n).padStart(2, '0');

/** Soma (ou subtrai) minutos, dando a volta na meia-noite. */
export function shiftTime(time: string, minutes: number): string {
  const total = (hourOf(time) * 60 + minuteOf(time) + minutes + DAY) % DAY;
  return `${pad(Math.floor(total / 60))}:${pad(total % 60)}`;
}

/** Como se fala, igual ao `spoken_time` da API: "7h", "7h30", "0h05", "12h". */
export function spokenTime(time: string): string {
  const minute = minuteOf(time);
  return `${hourOf(time)}h${minute === 0 ? '' : pad(minute)}`;
}

/** Ajuda a perceber um 19h escolhido no lugar de 7h. */
export function dayPeriod(time: string): string {
  const hour = hourOf(time);
  if (hour < 5) return ptBR.wakeTime.dawn;
  if (hour < 12) return ptBR.wakeTime.morning;
  if (hour < 18) return ptBR.wakeTime.afternoon;
  return ptBR.wakeTime.night;
}
