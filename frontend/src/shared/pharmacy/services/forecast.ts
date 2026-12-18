/**
 * Demand forecast — deliberately simple and explainable so a pharmacist can
 * check it by hand:
 *
 * 1. De-seasonalise the last 28 days (divide each day by its weekday and
 *    season factor) and take the mean → the underlying daily "level".
 * 2. Trend = level ÷ level of the 28 days before, damped by half, capped ±20%.
 * 3. Forecast for a future day = level × trend × weekday × season of that day,
 *    plus a small lift when patients nearby searched for it and did not find it.
 * 4. Band = ±1.28 × daily residual spread × √horizon (≈80% interval).
 *
 * Stock rules: days of cover = stock ÷ forecast daily demand; shortage risk when
 * cover < supplier lead time (+2 days safety); expiry risk when, consuming
 * batches first-expiry-first-out, a batch cannot sell through before it expires.
 */
import { medicineById } from '../mock/medicines'
import { WEEKDAY, daysFromToday, salesHistory, seasonal, DAY, TODAY } from '../mock/sales'
import type { Confidence, Forecast, StockBatch } from '../types'

const mean = (xs: number[]) => (xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : 0)

function factorFor(medicineId: string, d: Date) {
  return WEEKDAY[d.getDay()] * seasonal(medicineById(medicineId).category, d.getMonth())
}

/** Level + trend fitted on history ending `endOffset` days before today (0 = yesterday). */
export function fit(medicineId: string, endOffset = 0) {
  const rows = salesHistory(medicineId)
  const end = rows.length - endOffset
  const window = rows.slice(end - 28, end)
  const prior = rows.slice(end - 56, end - 28)
  const deseas = (r: { date: string; units: number }) => r.units / factorFor(medicineId, new Date(r.date + 'T00:00:00'))
  const level = mean(window.map(deseas))
  const priorLevel = mean(prior.map(deseas))
  const rawTrend = priorLevel > 0 ? level / priorLevel : 1
  const trend = Math.min(1.2, Math.max(0.8, 1 + (rawTrend - 1) * 0.5))
  const spread = Math.sqrt(mean(window.map((r) => (deseas(r) - level) ** 2)))
  return { level, trend, rawTrend, spread }
}

/** Daily forecast for each of the next `days` days starting `startOffset` days from today. */
export function projectDaily(medicineId: string, days: number, lift = 1, startOffset = 0, model = fit(medicineId)) {
  return Array.from({ length: days }, (_, i) => {
    const d = daysFromToday(startOffset + i)
    return model.level * model.trend * lift * factorFor(medicineId, d)
  })
}

export function confidenceFromSpread(level: number, spread: number): Confidence {
  if (level <= 0.2) return 'low'
  const cv = spread / level
  return cv < 0.2 ? 'high' : cv < 0.35 ? 'medium' : 'low'
}

export function computeForecast(
  medicineId: string,
  horizon: 7 | 30,
  stock: number,
  leadDays: number,
  unmetSearches: number,
): Forecast {
  const model = fit(medicineId)
  const lift = 1 + Math.min(0.15, unmetSearches * 0.01)
  const daily = projectDaily(medicineId, horizon, lift, 0, model)
  const expected = daily.reduce((a, b) => a + b, 0)
  const band = 1.28 * model.spread * model.trend * Math.sqrt(horizon)
  const dailyRate = expected / horizon

  // Walk forward day by day to find when stock runs out.
  let left = stock
  let stockOutInDays: number | null = null
  const long = projectDaily(medicineId, 120, lift, 0, model)
  for (let i = 0; i < long.length; i++) {
    left -= long[i]
    if (left <= 0) {
      stockOutInDays = i
      break
    }
  }
  if (dailyRate < 0.05) stockOutInDays = null

  const safety = Math.ceil(dailyRate * 2)
  const m = medicineById(medicineId)
  const month = TODAY.getMonth()
  const season = seasonal(m.category, month)
  const reasons: string[] = []
  if (season > 1.05) reasons.push(`Season: ${m.category.toLowerCase()} medicines usually sell ${Math.round((season - 1) * 100)}% more this month.`)
  if (model.rawTrend > 1.05) reasons.push(`Recent trend: the last 4 weeks sold ${Math.round((model.rawTrend - 1) * 100)}% more than the 4 weeks before.`)
  else if (model.rawTrend < 0.95) reasons.push(`Recent trend: the last 4 weeks sold ${Math.round((1 - model.rawTrend) * 100)}% less than the 4 weeks before.`)
  else reasons.push('Recent trend: sales have been steady for the last 8 weeks.')
  if (unmetSearches > 0) reasons.push(`Local searches: ${unmetSearches} patients nearby searched for it and did not find it this month.`)
  reasons.push('Weekdays: Saturdays are busiest, Sundays quietest.')

  return {
    medicineId,
    horizon,
    dailyRate,
    expected: Math.round(expected),
    lower: Math.max(0, Math.round(expected - band)),
    upper: Math.round(expected + band),
    daysOfCover: dailyRate > 0.05 ? stock / dailyRate : null,
    stockOutInDays,
    reorderPoint: Math.ceil(dailyRate * leadDays + safety),
    confidence: confidenceFromSpread(model.level, model.spread),
    reasons,
    updatedAt: new Date(Date.now() - 10 * 60000).toISOString(),
  }
}

/**
 * Units of each batch expected to be left unsold at its expiry, consuming
 * the earliest expiry first (FEFO).
 */
export function expiryRisk(medicineId: string, batches: StockBatch[]) {
  const daily = projectDaily(medicineId, 1)[0] || fit(medicineId).level
  const sorted = [...batches].sort((a, b) => a.expiry.localeCompare(b.expiry))
  let soldBefore = 0
  return sorted.map((b) => {
    const days = Math.round((new Date(b.expiry + 'T00:00:00').getTime() - TODAY.getTime()) / DAY)
    const capacity = Math.max(0, daily * days - soldBefore)
    const sold = Math.min(b.quantity, capacity)
    soldBefore += sold
    return { batch: b, daysToExpiry: days, unitsAtRisk: Math.max(0, Math.round(b.quantity - sold)) }
  })
}

/**
 * Back-test over the last 30 days: forecast each day from data available 30
 * days ago, against a flat 28-day moving average baseline. MAPE is computed
 * on weekly totals, which is how pharmacies reorder.
 */
export function backtest(medicineId: string) {
  const rows = salesHistory(medicineId)
  const actual = rows.slice(-30)
  const model = fit(medicineId, 30)
  const predicted = projectDaily(medicineId, 30, 1, -30, model)
  const ma = mean(rows.slice(-58, -30).map((r) => r.units))
  const series = actual.map((r, i) => ({ date: r.date, actual: r.units, forecast: Math.round(predicted[i] * 10) / 10, baseline: Math.round(ma * 10) / 10 }))
  const weekly = (k: 'actual' | 'forecast' | 'baseline') =>
    [0, 1, 2, 3].map((w) => series.slice(w * 7 + 2, w * 7 + 9).reduce((n, r) => n + r[k], 0))
  const a = weekly('actual')
  const ape = (p: number[]) => mean(a.map((x, i) => (x > 0 ? Math.abs(x - p[i]) / x : 0))) * 100
  return { series, mape: ape(weekly('forecast')), baselineMape: ape(weekly('baseline')) }
}
