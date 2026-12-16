/**
 * SPIKE TEST (Завдання 4)
 *
 * Мета: реакція на раптовий сплеск. Нормальний рівень 100 VU,
 * за 15 секунд - стрибок до 2000 VU, 1 хвилина сплеску, різкий спад
 * назад до 100 VU і 2 хвилини спостереження за відновленням.
 */
import { userSession } from '../utils/user-flow.js';

export const options = {
  stages: [
    { duration: '1m', target: 100 },   // нормальний рівень
    { duration: '1m', target: 100 },
    { duration: '15s', target: 2000 }, // сплеск
    { duration: '1m', target: 2000 },
    { duration: '15s', target: 100 },  // різкий спад
    { duration: '2m', target: 100 },   // відновлення
    { duration: '15s', target: 0 },
  ],
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<2000'],
  },
  userAgent: 'K6-SpikeTest/1.0',
};

export default function () {
  userSession();
}
