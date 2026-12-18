import { MEDICINES as PATIENT_MEDICINES } from '../../medifind/mock/medicines'
import type { Category, Medicine } from '../types'

/**
 * 120 medicines: the patient app's 40 (same ids, so reservations and searches
 * line up) plus 80 more stocked by a typical neighbourhood pharmacy.
 */

const SALT_CATEGORY: Record<string, Category> = {
  Paracetamol: 'Fever & pain',
  Metformin: 'Diabetes',
  Amlodipine: 'Cardiac & BP',
  Atorvastatin: 'Cardiac & BP',
  Pantoprazole: 'Gastro',
  Azithromycin: 'Antibiotic',
  'Amoxicillin + Clavulanic acid': 'Antibiotic',
  Cetirizine: 'Allergy',
  Telmisartan: 'Cardiac & BP',
  'Montelukast + Levocetirizine': 'Allergy',
  Salbutamol: 'Respiratory',
  'Insulin glargine': 'Diabetes',
  'Human insulin (regular)': 'Diabetes',
  'Insulin aspart': 'Diabetes',
  Levetiracetam: 'Neuro',
  Phenytoin: 'Neuro',
  'Sodium valproate': 'Neuro',
  Levothyroxine: 'Thyroid',
  'Isosorbide dinitrate': 'Cardiac & BP',
  Aspirin: 'Cardiac & BP',
  Clopidogrel: 'Cardiac & BP',
  'Ambroxol + Levosalbutamol + Guaifenesin': 'Cold & flu',
}

// brand | salt | strength | form | manufacturer | category | flags (c = critical, r = restricted)
const EXTRA = `
Crocin Advance|Paracetamol|500 mg|Tablet|GSK|Fever & pain|
Combiflam|Ibuprofen + Paracetamol|400 mg / 325 mg|Tablet|Sanofi|Fever & pain|
Brufen 400|Ibuprofen|400 mg|Tablet|Abbott|Fever & pain|
Zerodol-SP|Aceclofenac + Paracetamol + Serratiopeptidase|100/325/15 mg|Tablet|Ipca|Fever & pain|
Meftal Spas|Mefenamic acid + Dicyclomine|250 mg / 10 mg|Tablet|Blue Cross|Fever & pain|
Volini Gel|Diclofenac|30 g|Gel|Sun Pharma|Fever & pain|
Ultracet|Tramadol + Paracetamol|37.5 mg / 325 mg|Tablet|Janssen|Fever & pain|r
Sinarest|Paracetamol + Phenylephrine + Chlorpheniramine|500/10/2 mg|Tablet|Centaur|Cold & flu|
Vicks Action 500|Paracetamol + Phenylephrine + Caffeine|500 mg|Tablet|P&G|Cold & flu|
Benadryl Cough Syrup|Diphenhydramine + Ammonium chloride|100 ml|Syrup|J&J|Cold & flu|
Grilinctus Syrup|Dextromethorphan + Chlorpheniramine|100 ml|Syrup|Franco-Indian|Cold & flu|
Alex Syrup|Dextromethorphan + Phenylephrine|100 ml|Syrup|Glenmark|Cold & flu|
Otrivin Nasal Drops|Xylometazoline|0.1%|Drops|GSK|Cold & flu|
Cheston Cold|Cetirizine + Paracetamol + Phenylephrine|5/325/10 mg|Tablet|Cipla|Cold & flu|
Coldact|Chlorpheniramine + Phenylephrine|8 mg / 20 mg|Capsule|Ranbaxy|Cold & flu|
Mox 500|Amoxicillin|500 mg|Capsule|Ranbaxy|Antibiotic|
Novamox 500|Amoxicillin|500 mg|Capsule|Cipla|Antibiotic|
Cifran 500|Ciprofloxacin|500 mg|Tablet|Sun Pharma|Antibiotic|
Ciplox 500|Ciprofloxacin|500 mg|Tablet|Cipla|Antibiotic|
Taxim-O 200|Cefixime|200 mg|Tablet|Alkem|Antibiotic|
Zifi 200|Cefixime|200 mg|Tablet|FDC|Antibiotic|
Oflox 200|Ofloxacin|200 mg|Tablet|Cipla|Antibiotic|
Doxt-SL|Doxycycline|100 mg|Capsule|Dr. Reddy’s|Antibiotic|
Metrogyl 400|Metronidazole|400 mg|Tablet|J.B. Chemicals|Antibiotic|
Norflox-TZ|Norfloxacin + Tinidazole|400 mg / 600 mg|Tablet|Cipla|Antibiotic|
Glimisave M2|Glimepiride + Metformin|2 mg / 500 mg|Tablet|Eris|Diabetes|
Amaryl 2|Glimepiride|2 mg|Tablet|Sanofi|Diabetes|
Janumet 50/500|Sitagliptin + Metformin|50 mg / 500 mg|Tablet|MSD|Diabetes|
Galvus Met 50/500|Vildagliptin + Metformin|50 mg / 500 mg|Tablet|Novartis|Diabetes|
Istamet 50/500|Sitagliptin + Metformin|50 mg / 500 mg|Tablet|Sun Pharma|Diabetes|
Mixtard 30/70|Human insulin (premix)|40 IU/ml|Injection|Novo Nordisk|Diabetes|cr
Glucon-D|Dextrose|500 g|Powder|Zydus|Diabetes|
Losar 50|Losartan|50 mg|Tablet|Unichem|Cardiac & BP|
Repace 50|Losartan|50 mg|Tablet|Sun Pharma|Cardiac & BP|
Concor 5|Bisoprolol|5 mg|Tablet|Merck|Cardiac & BP|
Metolar XR 50|Metoprolol|50 mg|Tablet|Cipla|Cardiac & BP|
Rosuvas 10|Rosuvastatin|10 mg|Tablet|Sun Pharma|Cardiac & BP|
Lasix 40|Furosemide|40 mg|Tablet|Sanofi|Cardiac & BP|c
Dytor 10|Torsemide|10 mg|Tablet|Cipla|Cardiac & BP|
Acitrom 2|Acenocoumarol|2 mg|Tablet|Abbott|Cardiac & BP|cr
Cardace 5|Ramipril|5 mg|Tablet|Sanofi|Cardiac & BP|
Nitrocontin 2.6|Nitroglycerin|2.6 mg|Tablet|Modi-Mundi|Cardiac & BP|c
Rantac 150|Ranitidine|150 mg|Tablet|J.B. Chemicals|Gastro|
Omez 20|Omeprazole|20 mg|Capsule|Dr. Reddy’s|Gastro|
Razo 20|Rabeprazole|20 mg|Tablet|Dr. Reddy’s|Gastro|
Digene Gel|Magnesium hydroxide + Simethicone|200 ml|Syrup|Abbott|Gastro|
Gelusil MPS|Aluminium hydroxide + Magnesium hydroxide|200 ml|Syrup|Pfizer|Gastro|
Ondem 4|Ondansetron|4 mg|Tablet|Alkem|Gastro|
Emeset 4|Ondansetron|4 mg|Tablet|Cipla|Gastro|
Electral|Oral rehydration salts|21.8 g|Powder|FDC|Gastro|
Econorm|Saccharomyces boulardii|250 mg|Sachet|Dr. Reddy’s|Gastro|
Dulcolax|Bisacodyl|5 mg|Tablet|Sanofi|Gastro|
Loperamide 2|Loperamide|2 mg|Capsule|Cipla|Gastro|
Duolin Respules|Levosalbutamol + Ipratropium|2.5 ml|Respule|Cipla|Respiratory|c
Budecort Respules|Budesonide|0.5 mg|Respule|Cipla|Respiratory|c
Seroflo 250|Salmeterol + Fluticasone|50/250 mcg|Inhaler|Cipla|Respiratory|c
Foracort 200|Formoterol + Budesonide|6/200 mcg|Inhaler|Cipla|Respiratory|c
Deriphyllin Retard 150|Etofylline + Theophylline|150 mg|Tablet|Zydus|Respiratory|
Allegra 120|Fexofenadine|120 mg|Tablet|Sanofi|Allergy|
Avil 25|Pheniramine|25 mg|Tablet|Sanofi|Allergy|
Levocet 5|Levocetirizine|5 mg|Tablet|Hetero|Allergy|
Atarax 25|Hydroxyzine|25 mg|Tablet|Dr. Reddy’s|Allergy|
Gabapin 300|Gabapentin|300 mg|Capsule|Intas|Neuro|r
Pregabid 75|Pregabalin|75 mg|Capsule|Cipla|Neuro|r
Tegretol 200|Carbamazepine|200 mg|Tablet|Novartis|Neuro|cr
Stemetil MD|Prochlorperazine|5 mg|Tablet|Abbott|Neuro|
Vertin 16|Betahistine|16 mg|Tablet|Abbott|Neuro|
Thyrox 50|Levothyroxine|50 mcg|Tablet|Macleods|Thyroid|r
Neomercazole 5|Carbimazole|5 mg|Tablet|Abbott|Thyroid|r
Becosules Z|Vitamin B-complex + Zinc|—|Capsule|Pfizer|Vitamins|
Shelcal 500|Calcium + Vitamin D3|500 mg|Tablet|Torrent|Vitamins|
Uprise D3 60K|Cholecalciferol|60000 IU|Capsule|Alkem|Vitamins|
Limcee|Vitamin C|500 mg|Tablet|Abbott|Vitamins|
Zincovit|Multivitamin + Zinc|—|Tablet|Apex|Vitamins|
Livogen|Ferrous fumarate + Folic acid|152 mg / 1.5 mg|Tablet|Merck|Vitamins|
Neurobion Forte|Vitamin B1 + B6 + B12|—|Tablet|Merck|Vitamins|
Betnovate-N|Betamethasone + Neomycin|20 g|Cream|GSK|Skin|
Candid Cream|Clotrimazole|1%|Cream|Glenmark|Skin|
Soframycin|Framycetin|30 g|Cream|Sanofi|Skin|
Fourderm|Clobetasol + Neomycin + Miconazole|15 g|Cream|Mankind|Skin|
`

const CATEGORY_TWEAKS: Record<string, Category> = {}

export const MEDICINES: Medicine[] = [
  ...PATIENT_MEDICINES.map((m) => ({ ...m, category: CATEGORY_TWEAKS[m.id] ?? SALT_CATEGORY[m.salt] ?? 'Fever & pain' })),
  ...EXTRA.trim()
    .split('\n')
    .map((line, i) => {
      const [brand, salt, strength, form, manufacturer, category, flags = ''] = line.split('|')
      return {
        id: `m${41 + i}`,
        brand,
        salt,
        strength,
        form,
        manufacturer,
        category: category as Category,
        critical: flags.includes('c'),
        restricted: flags.includes('r'),
      }
    }),
]

export const CATEGORIES: Category[] = [
  'Fever & pain',
  'Cold & flu',
  'Antibiotic',
  'Diabetes',
  'Cardiac & BP',
  'Gastro',
  'Respiratory',
  'Allergy',
  'Neuro',
  'Thyroid',
  'Vitamins',
  'Skin',
]

const byId = new Map(MEDICINES.map((m) => [m.id, m]))

export function upsertPharmacyMedicinesCache(items: Medicine[]) {
  for (const item of items) {
    const idx = MEDICINES.findIndex((m) => m.id === item.id)
    if (idx >= 0) {
      const merged = { ...MEDICINES[idx], ...item }
      MEDICINES[idx] = merged
      byId.set(item.id, merged)
    } else {
      MEDICINES.push(item)
      byId.set(item.id, item)
    }
  }
}

export const medicineById = (id: string): Medicine =>
  byId.get(id) ?? {
    id,
    brand: id,
    salt: 'Unknown',
    strength: '',
    form: 'Tablet',
    manufacturer: '',
    category: 'Fever & pain',
    critical: false,
    restricted: false,
  }
