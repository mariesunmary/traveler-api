/**
 * LOAD TEST (Завдання 2)
 *
 * Мета: перевірити поведінку API під очікуваним піковим навантаженням.
 * Поступове наростання до 700 одночасних користувачів, утримання 8 хвилин
 * (достатньо, щоб помітити деградацію), плавне зниження.
 *
 * Кожен VU виконує сесію з utils/user-flow.js (перегляд, створення плану,
 * локації, редагування з optimistic locking, видалення).
 */
import { DEFAULT_THRESHOLDS } from '../config/endpoints.js';
import { userSession } from '../utils/user-flow.js';

export const options = {
  stages: [
    { duration: '3m', target: 700 }, // наростання
    { duration: '8m', target: 700 }, // утримання пікового навантаження
    { duration: '2m', target: 0 },   // зниження
  ],
  thresholds: {
    ...DEFAULT_THRESHOLDS,
    sessions_completed: ['rate>0.99'],
  },
  userAgent: 'K6-LoadTest/1.0',
};

export default function () {
  userSession();
}
