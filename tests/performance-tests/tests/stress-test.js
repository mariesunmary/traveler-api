/**
 * STRESS TEST (Завдання 3)
 *
 * Мета: знайти межу системи і точку відмови. Навантаження зростає сходинками
 * по 2 хвилини: 200 -> 500 -> 800 -> 1100 -> 1500 -> 2000 -> 3000 VU.
 * Після піку - різке зниження до 100 VU і 3 хвилини спостереження,
 * чи повертаються метрики до норми (відновлення після перевантаження).
 */
import { STRESS_THRESHOLDS } from '../config/endpoints.js';
import { userSession } from '../utils/user-flow.js';

export const options = {
  stages: [
    { duration: '1m', target: 200 },
    { duration: '1m', target: 200 },
    { duration: '1m', target: 500 },
    { duration: '1m', target: 500 },
    { duration: '1m', target: 800 },
    { duration: '1m', target: 800 },
    { duration: '1m', target: 1100 },
    { duration: '1m', target: 1100 },
    { duration: '1m', target: 1500 },
    { duration: '1m', target: 1500 },
    { duration: '1m', target: 2000 },
    { duration: '1m', target: 2000 },
    { duration: '1m', target: 3000 },
    { duration: '1m', target: 3000 }, // критичне навантаження
    { duration: '1m', target: 100 },  // зняття навантаження
    { duration: '3m', target: 100 },  // відновлення
    { duration: '30s', target: 0 },
  ],
  thresholds: STRESS_THRESHOLDS,
  userAgent: 'K6-StressTest/1.0',
};

export default function () {
  userSession();
}
