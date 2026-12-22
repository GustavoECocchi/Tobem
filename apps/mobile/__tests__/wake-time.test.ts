import { dayPeriod, shiftTime, spokenTime } from '@/lib/wake-time';

test.each([
  ['07:00', 60, '08:00'],
  ['07:00', -15, '06:45'],
  ['23:45', 15, '00:00'],
  ['23:30', 60, '00:30'],
  ['00:00', -15, '23:45'],
  ['00:30', -60, '23:30'],
])('shiftTime(%s, %i) = %s', (time, minutes, expected) => {
  expect(shiftTime(time, minutes)).toBe(expected);
});

// Os mesmos casos do `spoken_time` da API (apps/api/tests/test_alert_texts.py).
test.each([
  ['07:00', '7h'],
  ['07:30', '7h30'],
  ['00:05', '0h05'],
  ['12:00', '12h'],
  ['09:02', '9h02'],
  ['23:59', '23h59'],
])('spokenTime(%s) = %s', (time, spoken) => {
  expect(spokenTime(time)).toBe(spoken);
});

test.each([
  ['00:00', 'da madrugada'],
  ['04:45', 'da madrugada'],
  ['05:00', 'da manhã'],
  ['11:45', 'da manhã'],
  ['12:00', 'da tarde'],
  ['17:45', 'da tarde'],
  ['18:00', 'da noite'],
  ['23:45', 'da noite'],
])('dayPeriod(%s) = %s', (time, period) => {
  expect(dayPeriod(time)).toBe(period);
});
