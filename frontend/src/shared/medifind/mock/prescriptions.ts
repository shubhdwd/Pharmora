import type { Prescription } from '../types'

/** Three sample digital prescriptions. Any uploaded file / scanned QR / ID resolves to one of these. */
export const PRESCRIPTIONS: Prescription[] = [
  {
    id: 'RX-2024-1001',
    issuedBy: 'Dr. Meera Kulkarni',
    clinic: 'Kulkarni Diabetes Care, Kalyan West',
    issuedOn: '2025-01-14',
    items: [
      { id: 'i1', medicineId: 'm04', name: 'Glycomet 500', strength: '500 mg', form: 'Tablet', quantity: '60 tablets', duration: '30 days' },
      { id: 'i2', medicineId: 'm20', name: 'Telma 40', strength: '40 mg', form: 'Tablet', quantity: '30 tablets', duration: '30 days' },
      { id: 'i3', medicineId: 'm10', name: 'Atorva 10', strength: '10 mg', form: 'Tablet', quantity: '30 tablets', duration: '30 days' },
      { id: 'i4', medicineId: 'm37', name: 'Ecosprin 75', strength: '75 mg', form: 'Tablet', quantity: '30 tablets', duration: '30 days' },
      { id: 'i5', medicineId: 'm12', name: 'Pan 40', strength: '40 mg', form: 'Tablet', quantity: '15 tablets', duration: '15 days' },
      { id: 'i6', medicineId: 'm26', name: 'Lantus SoloStar', strength: '100 IU/ml', form: 'Insulin pen', quantity: '3 pens', duration: '30 days' },
    ],
  },
  {
    id: 'RX-2024-1002',
    issuedBy: 'Dr. Anil Patwardhan',
    clinic: 'Sanjeevani Clinic, Kalyan East',
    issuedOn: '2025-01-18',
    items: [
      { id: 'i1', medicineId: 'm17', name: 'Moxikind-CV 625', strength: '625 mg', form: 'Tablet', quantity: '10 tablets', duration: '5 days' },
      { id: 'i2', medicineId: 'm01', name: 'Dolo 650', strength: '650 mg', form: 'Tablet', quantity: '10 tablets', duration: '5 days' },
      { id: 'i3', medicineId: 'm18', name: 'Cetzine 10', strength: '10 mg', form: 'Tablet', quantity: '5 tablets', duration: '5 days' },
      { id: 'i4', medicineId: 'm13', name: 'Pantocid 40', strength: '40 mg', form: 'Tablet', quantity: '5 tablets', duration: '5 days' },
    ],
  },
  {
    id: 'RX-2024-1003',
    issuedBy: 'Dr. Sana Shaikh',
    clinic: 'NeuroCare Centre, Khadakpada',
    issuedOn: '2025-01-20',
    items: [
      { id: 'i1', medicineId: 'm30', name: 'Levipil 500', strength: '500 mg', form: 'Tablet', quantity: '60 tablets', duration: '30 days' },
      { id: 'i2', medicineId: 'm24', name: 'Asthalin Inhaler', strength: '100 mcg', form: 'Inhaler', quantity: '1 inhaler', duration: 'As needed' },
      { id: 'i3', medicineId: 'm22', name: 'Montair LC', strength: '10 mg / 5 mg', form: 'Tablet', quantity: '30 tablets', duration: '30 days' },
    ],
  },
]
