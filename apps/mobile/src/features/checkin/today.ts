import { localDateOf, sun0 } from '@tobem/shared/occurrence-time';

import type { DeviceSchedule } from '@/lib/api/device';

export type Pending = { scheduleId: string; localDate: string };

/**
 * O bom dia de hoje ainda por responder, no dia do idoso (não no do celular), ou `null` se nenhuma
 * versão vale hoje, se há folga agora ou se já foi respondido. A janela de antecedência é do PR 7.
 */
export function pendingToday(data: DeviceSchedule, now: Date): Pending | null {
  const localDate = localDateOf(now, data.elder.timezone);
  const version = data.schedules.find(
    (s) =>
      s.validFrom <= localDate &&
      (s.validUntil === null || localDate <= s.validUntil) &&
      s.daysOfWeek.includes(sun0(localDate)),
  );
  if (!version) return null;
  if (data.pauses.some((p) => new Date(p.startsAt) <= now && now < new Date(p.endsAt))) return null;
  if (data.answered.some((a) => a.scheduleId === version.id && a.localDate === localDate)) return null;
  return { scheduleId: version.id, localDate };
}
