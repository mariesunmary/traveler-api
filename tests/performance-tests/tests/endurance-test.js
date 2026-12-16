/**
 * ENDURANCE / SOAK TEST (Завдання 5)
 *
 * Мета: стабільність під помірним тривалим навантаженням - витоки пам'яті,
 * вичерпання з'єднань, деградація з ростом обсягу даних.
 * 400 VU (~половина від межі, знайденої в load/stress) протягом 30 хвилин.
 */
import { DEFAULT_THRESHOLDS } from '../config/endpoints.js';
import { userSession } from '../utils/user-flow.js';

export const options = {
  stages: [
    { duration: '2m', target: 400 },  // наростання
    { duration: '30m', target: 400 }, // тривале навантаження
    { duration: '2m', target: 0 },    // зниження
  ],
  thresholds: {
    ...DEFAULT_THRESHOLDS,
    sessions_completed: ['rate>0.99'],
  },
  userAgent: 'K6-EnduranceTest/1.0',
};

export default function () {
  userSession();
}
