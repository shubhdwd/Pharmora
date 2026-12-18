import { normalizeMedicineQuery } from '../i18n/medicineLocale'
import type { Medicine } from '../types'

/**
 * Typo-tolerant medicine search against brand and salt.
 * Scoring (higher is better):
 *   exact prefix of brand/salt  → 100
 *   substring                    → 80
 *   per-word edit distance ≤ k   → 60 − 10·distance
 * where k grows with query length (1 for ≤4 chars, 2 above), so "glycomat",
 * "paracetmol" or "atorvstatin" still find their medicine.
 */

const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9 ]/g, ' ').replace(/\s+/g, ' ').trim()

/** Optimal-string-alignment distance (Levenshtein + adjacent transpositions). */
function editDistance(a: string, b: string) {
  const d: number[][] = Array.from({ length: a.length + 1 }, (_, i) => [i, ...Array(b.length).fill(0)])
  for (let j = 1; j <= b.length; j++) d[0][j] = j
  for (let i = 1; i <= a.length; i++) {
    for (let j = 1; j <= b.length; j++) {
      const cost = a[i - 1] === b[j - 1] ? 0 : 1
      d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cost)
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) {
        d[i][j] = Math.min(d[i][j], d[i - 2][j - 2] + 1)
      }
    }
  }
  return d[a.length][b.length]
}

function scoreField(query: string, field: string) {
  const f = norm(field)
  if (f.startsWith(query)) return 100
  if (f.includes(query)) return 80
  const allowed = query.length <= 4 ? 1 : 2
  let best = Infinity
  for (const word of f.split(' ')) {
    // Compare against the word's prefix of the same length, so partial typing works.
    const prefix = word.slice(0, Math.max(query.length, 3))
    best = Math.min(best, editDistance(query, prefix), editDistance(query, word))
  }
  return best <= allowed ? 60 - best * 10 : 0
}

export function fuzzySearch(query: string, list: Medicine[], limit = 8) {
  const q = norm(normalizeMedicineQuery(query))
  if (q.length < 2) return []
  return list
    .map((m) => ({ m, s: Math.max(scoreField(q, m.brand), scoreField(q, m.salt) - 5) }))
    .filter((x) => x.s > 0)
    .sort((a, b) => b.s - a.s || a.m.brand.localeCompare(b.m.brand))
    .slice(0, limit)
    .map((x) => x.m)
}
