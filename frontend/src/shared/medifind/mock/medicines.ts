import type { Medicine } from '../types'

/**
 * 40 medicines common in Indian pharmacies. Several share salt + strength + form
 * so that substitutes can be derived (see mock/substitutes.ts).
 * restricted: never show substitutes (insulin, anti-epileptics, thyroid, anticoagulant).
 * critical: surfaced in emergency mode and the critical quick-chips.
 */
export const MEDICINES: Medicine[] = [
  // Paracetamol 650 tablet — 3 brands
  { id: 'm01', brand: 'Dolo 650', salt: 'Paracetamol', strength: '650 mg', form: 'Tablet', manufacturer: 'Micro Labs', restricted: false, critical: false },
  { id: 'm02', brand: 'Calpol 650', salt: 'Paracetamol', strength: '650 mg', form: 'Tablet', manufacturer: 'GSK', restricted: false, critical: false },
  { id: 'm03', brand: 'Pacimol 650', salt: 'Paracetamol', strength: '650 mg', form: 'Tablet', manufacturer: 'Ipca', restricted: false, critical: false },
  // Metformin 500 — 3 brands
  { id: 'm04', brand: 'Glycomet 500', salt: 'Metformin', strength: '500 mg', form: 'Tablet', manufacturer: 'USV', restricted: false, critical: false },
  { id: 'm05', brand: 'Gluconorm 500', salt: 'Metformin', strength: '500 mg', form: 'Tablet', manufacturer: 'Lupin', restricted: false, critical: false },
  { id: 'm06', brand: 'Obimet 500', salt: 'Metformin', strength: '500 mg', form: 'Tablet', manufacturer: 'Abbott', restricted: false, critical: false },
  // Amlodipine 5
  { id: 'm07', brand: 'Amlong 5', salt: 'Amlodipine', strength: '5 mg', form: 'Tablet', manufacturer: 'Micro Labs', restricted: false, critical: false },
  { id: 'm08', brand: 'Amlopres 5', salt: 'Amlodipine', strength: '5 mg', form: 'Tablet', manufacturer: 'Cipla', restricted: false, critical: false },
  { id: 'm09', brand: 'Stamlo 5', salt: 'Amlodipine', strength: '5 mg', form: 'Tablet', manufacturer: 'Dr. Reddy’s', restricted: false, critical: false },
  // Atorvastatin 10
  { id: 'm10', brand: 'Atorva 10', salt: 'Atorvastatin', strength: '10 mg', form: 'Tablet', manufacturer: 'Zydus', restricted: false, critical: false },
  { id: 'm11', brand: 'Lipicure 10', salt: 'Atorvastatin', strength: '10 mg', form: 'Tablet', manufacturer: 'Intas', restricted: false, critical: false },
  // Pantoprazole 40
  { id: 'm12', brand: 'Pan 40', salt: 'Pantoprazole', strength: '40 mg', form: 'Tablet', manufacturer: 'Alkem', restricted: false, critical: false },
  { id: 'm13', brand: 'Pantocid 40', salt: 'Pantoprazole', strength: '40 mg', form: 'Tablet', manufacturer: 'Sun Pharma', restricted: false, critical: false },
  // Azithromycin 500
  { id: 'm14', brand: 'Azithral 500', salt: 'Azithromycin', strength: '500 mg', form: 'Tablet', manufacturer: 'Alembic', restricted: false, critical: false },
  { id: 'm15', brand: 'Azee 500', salt: 'Azithromycin', strength: '500 mg', form: 'Tablet', manufacturer: 'Cipla', restricted: false, critical: false },
  // Amoxicillin + Clavulanate 625
  { id: 'm16', brand: 'Augmentin 625 Duo', salt: 'Amoxicillin + Clavulanic acid', strength: '625 mg', form: 'Tablet', manufacturer: 'GSK', restricted: false, critical: false },
  { id: 'm17', brand: 'Moxikind-CV 625', salt: 'Amoxicillin + Clavulanic acid', strength: '625 mg', form: 'Tablet', manufacturer: 'Mankind', restricted: false, critical: false },
  // Cetirizine 10
  { id: 'm18', brand: 'Cetzine 10', salt: 'Cetirizine', strength: '10 mg', form: 'Tablet', manufacturer: 'GSK', restricted: false, critical: false },
  { id: 'm19', brand: 'Okacet 10', salt: 'Cetirizine', strength: '10 mg', form: 'Tablet', manufacturer: 'Cipla', restricted: false, critical: false },
  // Telmisartan 40
  { id: 'm20', brand: 'Telma 40', salt: 'Telmisartan', strength: '40 mg', form: 'Tablet', manufacturer: 'Glenmark', restricted: false, critical: false },
  { id: 'm21', brand: 'Telmikind 40', salt: 'Telmisartan', strength: '40 mg', form: 'Tablet', manufacturer: 'Mankind', restricted: false, critical: false },
  // Montelukast + Levocetirizine
  { id: 'm22', brand: 'Montair LC', salt: 'Montelukast + Levocetirizine', strength: '10 mg / 5 mg', form: 'Tablet', manufacturer: 'Cipla', restricted: false, critical: false },
  { id: 'm23', brand: 'Montek LC', salt: 'Montelukast + Levocetirizine', strength: '10 mg / 5 mg', form: 'Tablet', manufacturer: 'Sun Pharma', restricted: false, critical: false },
  // Salbutamol inhaler — critical
  { id: 'm24', brand: 'Asthalin Inhaler', salt: 'Salbutamol', strength: '100 mcg', form: 'Inhaler', manufacturer: 'Cipla', restricted: false, critical: true },
  { id: 'm25', brand: 'Ventorlin Inhaler', salt: 'Salbutamol', strength: '100 mcg', form: 'Inhaler', manufacturer: 'GSK', restricted: false, critical: true },
  // Insulins — critical + restricted
  { id: 'm26', brand: 'Lantus SoloStar', salt: 'Insulin glargine', strength: '100 IU/ml', form: 'Insulin pen', manufacturer: 'Sanofi', restricted: true, critical: true },
  { id: 'm27', brand: 'Basalog Refill', salt: 'Insulin glargine', strength: '100 IU/ml', form: 'Insulin pen', manufacturer: 'Biocon', restricted: true, critical: true },
  { id: 'm28', brand: 'Huminsulin R', salt: 'Human insulin (regular)', strength: '40 IU/ml', form: 'Injection', manufacturer: 'Eli Lilly', restricted: true, critical: true },
  { id: 'm29', brand: 'NovoRapid FlexPen', salt: 'Insulin aspart', strength: '100 IU/ml', form: 'Insulin pen', manufacturer: 'Novo Nordisk', restricted: true, critical: true },
  // Anti-epileptics — restricted, some critical
  { id: 'm30', brand: 'Levipil 500', salt: 'Levetiracetam', strength: '500 mg', form: 'Tablet', manufacturer: 'Sun Pharma', restricted: true, critical: true },
  { id: 'm31', brand: 'Levera 500', salt: 'Levetiracetam', strength: '500 mg', form: 'Tablet', manufacturer: 'Intas', restricted: true, critical: true },
  { id: 'm32', brand: 'Eptoin 100', salt: 'Phenytoin', strength: '100 mg', form: 'Tablet', manufacturer: 'Abbott', restricted: true, critical: true },
  { id: 'm33', brand: 'Valparin Chrono 500', salt: 'Sodium valproate', strength: '500 mg', form: 'Tablet', manufacturer: 'Sanofi', restricted: true, critical: false },
  // Thyroid — restricted (narrow therapeutic index)
  { id: 'm34', brand: 'Thyronorm 50', salt: 'Levothyroxine', strength: '50 mcg', form: 'Tablet', manufacturer: 'Abbott', restricted: true, critical: false },
  { id: 'm35', brand: 'Eltroxin 50', salt: 'Levothyroxine', strength: '50 mcg', form: 'Tablet', manufacturer: 'GSK', restricted: true, critical: false },
  // Other critical
  { id: 'm36', brand: 'Sorbitrate 5', salt: 'Isosorbide dinitrate', strength: '5 mg', form: 'Tablet', manufacturer: 'Abbott', restricted: false, critical: true },
  { id: 'm37', brand: 'Ecosprin 75', salt: 'Aspirin', strength: '75 mg', form: 'Tablet', manufacturer: 'USV', restricted: false, critical: true },
  { id: 'm38', brand: 'Clopilet 75', salt: 'Clopidogrel', strength: '75 mg', form: 'Tablet', manufacturer: 'Sun Pharma', restricted: false, critical: false },
  // Syrups
  { id: 'm39', brand: 'Ascoril LS Syrup', salt: 'Ambroxol + Levosalbutamol + Guaifenesin', strength: '100 ml', form: 'Syrup', manufacturer: 'Glenmark', restricted: false, critical: false },
  { id: 'm40', brand: 'Crocin Suspension', salt: 'Paracetamol', strength: '120 mg/5 ml', form: 'Syrup', manufacturer: 'GSK', restricted: false, critical: false },
]

export function upsertMedicinesCache(items: Medicine[]) {
  for (const item of items) {
    const idx = MEDICINES.findIndex((m) => m.id === item.id)
    if (idx >= 0) MEDICINES[idx] = { ...MEDICINES[idx], ...item }
    else MEDICINES.push(item)
  }
}

export const medicineById = (id: string | null | undefined) =>
  MEDICINES.find((m) => m.id === id) ?? null
