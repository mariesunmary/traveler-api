/**
 * Спільний сценарій поведінки користувача TravelerAPI для load / stress /
 * spike / endurance тестів. Одна ітерація = одна сесія користувача.
 *
 * Співвідношення операцій ~ 55% читання / 45% запису:
 *  1. Переглядає список планів і відкриває 1-2 чужі плани
 *  2. Створює свій план і додає 2-3 локації (auto-order)
 *  3. Перечитує план, редагує його (optimistic locking, version)
 *  4. Редагує одну локацію (optimistic locking локацій, лаб. 1)
 *  5. У 70% сесій видаляє свій план наприкінці (чернетки, тести тощо),
 *     решта планів лишається в БД - обсяг даних росте, як у реальній системі
 *
 * Між кроками - think time 1-2 с (людина читає/заповнює форму).
 * 404 при відкритті чужого плану - нормальна ситуація: його могли щойно видалити.
 */

import http from 'k6/http';
import { check, group } from 'k6';
import { Counter, Rate, Trend } from 'k6/metrics';
import { ENDPOINTS, DEFAULT_HEADERS } from '../config/endpoints.js';
import {
  createTravelPlan,
  getTravelPlan,
  addLocation,
  updateTravelPlan,
  updateLocation,
  deleteTravelPlan,
  thinkTime,
} from './api-client.js';
import {
  generateTravelPlan,
  generateLocation,
  randomIntBetween,
  randomItem,
  roundMoney,
} from './data-generator.js';

export const sessionsCompleted = new Rate('sessions_completed');
export const sessionDuration = new Trend('session_duration', true);
export const conflicts409 = new Counter('conflicts_409');

// Перегляд списку планів (GET /api/travel-plans).
function browsePlans() {
  const res = http.get(ENDPOINTS.TRAVEL_PLANS, {
    headers: DEFAULT_HEADERS,
    tags: { type: 'read', endpoint: 'list' },
    responseCallback: http.expectedStatuses(200),
  });
  check(res, { 'list status 200': (r) => r.status === 200 });
  if (res.status !== 200) return [];
  // Список не має пагінації і з ростом БД важить мегабайти. Повний JSON.parse
  // на стороні k6 з'їдав би CPU генератора навантаження (він на тій самій машині),
  // тому id беремо регуляркою з початку відповіді (найсвіжіші плани).
  const head = res.body.substring(0, 20000);
  const ids = [];
  const re = /"id":"([0-9a-f-]{36})","title"/g;
  let m;
  while ((m = re.exec(head)) !== null && ids.length < 20) ids.push(m[1]);
  return ids;
}

function viewForeignPlan(id) {
  const res = http.get(ENDPOINTS.TRAVEL_PLAN_BY_ID(id), {
    headers: DEFAULT_HEADERS,
    tags: { type: 'read', endpoint: 'plan-by-id', name: `${ENDPOINTS.TRAVEL_PLANS}/:id` },
    responseCallback: http.expectedStatuses(200, 404),
  });
  check(res, { 'foreign plan 200/404': (r) => r.status === 200 || r.status === 404 });
}

export function userSession() {
  const started = Date.now();
  let completed = true;

  group('browse', () => {
    const ids = browsePlans();
    thinkTime(1, 2);
    const toView = Math.min(randomIntBetween(1, 2), ids.length);
    for (let i = 0; i < toView; i++) {
      viewForeignPlan(randomItem(ids));
      thinkTime(1, 2);
    }
  });

  const planData = generateTravelPlan();
  const plan = createTravelPlan(planData);
  if (!plan) {
    sessionsCompleted.add(0);
    thinkTime(1, 2);
    return;
  }
  thinkTime(1, 2);

  const locations = [];
  group('add locations', () => {
    const count = randomIntBetween(2, 3);
    for (let i = 0; i < count; i++) {
      const loc = addLocation(plan.id, generateLocation());
      if (loc) locations.push(loc); else completed = false;
      thinkTime(1, 2);
    }
  });

  group('edit plan', () => {
    const fresh = getTravelPlan(plan.id);
    if (!fresh) { completed = false; return; }
    thinkTime(1, 2);
    const updated = updateTravelPlan(plan.id, {
      title: `${planData.title} (edited)`,
      budget: roundMoney((fresh.budget || 1000) + 250),
      version: fresh.version,
    });
    if (!updated) completed = false;
    else if (updated.conflict) conflicts409.add(1);
    thinkTime(1, 2);

    if (locations.length > 0) {
      const loc = randomItem(locations);
      const res = updateLocation(loc.id, {
        notes: 'Booked tickets in advance',
        budget: roundMoney((loc.budget || 50) + 15),
        version: loc.version,
      });
      if (!res) completed = false;
      else if (res.conflict) conflicts409.add(1);
      thinkTime(1, 2);
    }
  });

  if (Math.random() < 0.7) {
    if (!deleteTravelPlan(plan.id)) completed = false;
  }

  sessionsCompleted.add(completed ? 1 : 0);
  sessionDuration.add(Date.now() - started);
  thinkTime(1, 2);
}
