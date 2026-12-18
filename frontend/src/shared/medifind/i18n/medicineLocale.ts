import type { Lang } from './strings'

/**
 * Maps Hindi/Marathi (Devanagari) medicine terms, brands, salts, dosage forms,
 * and common symptom words to canonical English search tokens so search works
 * seamlessly in any language.
 */
const QUERY_ALIASES: [string, string][] = [
  // Brands
  ['डोलो', 'dolo'],
  ['कैलपोल', 'calpol'],
  ['कॅलपोल', 'calpol'],
  ['पैसिमोल', 'pacimol'],
  ['पॅसिमोल', 'pacimol'],
  ['क्रोसिन', 'crocin'],
  ['ग्लाइकोमेट', 'glycomet'],
  ['ग्लायकोमेट', 'glycomet'],
  ['ग्लूकोनॉर्म', 'gluconorm'],
  ['अमलॉन्ग', 'amlong'],
  ['एटोरवा', 'atorva'],
  ['पैन', 'pan'],
  ['पॅन', 'pan'],
  ['पैंटोसिड', 'pantocid'],
  ['एज़िथ्रल', 'azithral'],
  ['ऑगमेंटिन', 'augmentin'],
  ['सेटज़िन', 'cetzine'],
  ['ओकासेट', 'okacet'],
  ['टेल्मा', 'telma'],
  ['मॉन्टेयर', 'montair'],
  ['अस्थालिन', 'asthalin'],
  ['वेंटोरलिन', 'ventorlin'],
  ['लैंटस', 'lantus'],
  ['लँटस', 'lantus'],
  ['बासालॉग', 'basalog'],
  ['ह्यूमिन्सुलिन', 'huminsulin'],
  ['नोवोरैपिड', 'novorapid'],
  ['लेविपिल', 'levipil'],
  ['लेवेरा', 'levera'],
  ['एप्टोइन', 'eptoin'],
  ['वैलपारिन', 'valparin'],
  ['थायरोनॉर्म', 'thyronorm'],
  ['एल्ट्रॉक्सिन', 'eltroxin'],
  ['सॉर्बिट्रेट', 'sorbitrate'],
  ['इकोस्प्रिन', 'ecosprin'],
  ['क्लोपिलेट', 'clopilet'],
  ['एस्कोरिल', 'ascoril'],
  // Salts & classes
  ['पैरासिटामोल', 'paracetamol'],
  ['पॅरासिटामॉल', 'paracetamol'],
  ['मेटफॉर्मिन', 'metformin'],
  ['एम्लोडिपिन', 'amlodipine'],
  ['एटोरवास्टेटिन', 'atorvastatin'],
  ['पैंटोप्राज़ोल', 'pantoprazole'],
  ['एज़िथ्रोमाइसिन', 'azithromycin'],
  ['अमोक्सिसिलिन', 'amoxicillin'],
  ['सिटीरिज़िन', 'cetirizine'],
  ['सिटिरिझिन', 'cetirizine'],
  ['टेल्मिसार्टन', 'telmisartan'],
  ['मोंटेलुकास्ट', 'montelukast'],
  ['सालबुटामोल', 'salbutamol'],
  ['इंसुलिन', 'insulin'],
  ['इन्सुलिन', 'insulin'],
  ['लेवेटिरासेटम', 'levetiracetam'],
  ['फ़ेनीटॉइन', 'phenytoin'],
  ['लेवोथायरोक्सिन', 'levothyroxine'],
  ['एस्पिरिन', 'aspirin'],
  ['क्लोपिडोग्रेल', 'clopidogrel'],
  // Forms
  ['गोली', 'tablet'],
  ['गोळी', 'tablet'],
  ['टैबलेट', 'tablet'],
  ['टॅबलेट', 'tablet'],
  ['इन्हेलर', 'inhaler'],
  ['इनहेलर', 'inhaler'],
  ['इंजेक्शन', 'injection'],
  ['सिरप', 'syrup'],
  ['कैप्सूल', 'capsule'],
  ['कॅप्सूल', 'capsule'],
  // Common symptom hints
  ['बुखार', 'paracetamol'],
  ['ताप', 'paracetamol'],
  ['दर्द', 'paracetamol'],
  ['दुखणे', 'paracetamol'],
  ['शुगर', 'metformin'],
  ['मधुमेह', 'metformin'],
  ['बीपी', 'amlodipine'],
  ['रक्तदाब', 'amlodipine'],
  ['दमा', 'salbutamol'],
  ['अस्थमा', 'salbutamol'],
  ['सांस', 'salbutamol'],
  ['गैस', 'pantoprazole'],
  ['एसिडिटी', 'pantoprazole'],
  ['ॲसिडिटी', 'pantoprazole'],
  ['एलर्जी', 'cetirizine'],
  ['ॲलर्जी', 'cetirizine'],
  ['खांसी', 'ascoril'],
  ['खोकला', 'ascoril'],
  ['थायरॉइड', 'levothyroxine'],
]

export function normalizeMedicineQuery(raw: string): string {
  let out = raw.trim()
  if (!out) return ''
  for (const [native, ascii] of QUERY_ALIASES) {
    if (out.includes(native)) {
      out = out.split(native).join(` ${ascii} `)
    }
  }
  return out.replace(/\s+/g, ' ').trim()
}

const FORM_LABELS: Record<string, { hi: string; mr: string }> = {
  tablet: { hi: 'गोली', mr: 'गोळी' },
  'insulin pen': { hi: 'इंसुलिन पेन', mr: 'इन्सुलिन पेन' },
  inhaler: { hi: 'इन्हेलर', mr: 'इनहेलर' },
  injection: { hi: 'इंजेक्शन', mr: 'इंजेक्शन' },
  syrup: { hi: 'सिरप', mr: 'सिरप' },
  capsule: { hi: 'कैप्सूल', mr: 'कॅप्सूल' },
  drops: { hi: 'ड्रॉप्स', mr: 'ड्रॉप्स' },
}

export function localizeForm(form: string, lang: Lang): string {
  if (lang === 'en') return form
  const entry = FORM_LABELS[form.trim().toLowerCase()]
  return entry ? entry[lang] : form
}

const BRAND_WORDS: [RegExp, { hi: string; mr: string }][] = [
  [/\bDolo\b/gi, { hi: 'डोलो', mr: 'डोलो' }],
  [/\bCalpol\b/gi, { hi: 'कैलपोल', mr: 'कॅलपोल' }],
  [/\bPacimol\b/gi, { hi: 'पैसिमोल', mr: 'पॅसिमोल' }],
  [/\bCrocin\b/gi, { hi: 'क्रोसिन', mr: 'क्रोसिन' }],
  [/\bGlycomet\b/gi, { hi: 'ग्लाइकोमेट', mr: 'ग्लायकोमेट' }],
  [/\bGluconorm\b/gi, { hi: 'ग्लूकोनॉर्म', mr: 'ग्लुकोनॉर्म' }],
  [/\bObimet\b/gi, { hi: 'ओबिमेट', mr: 'ओबिमेट' }],
  [/\bAmlong\b/gi, { hi: 'अमलॉन्ग', mr: 'अमलॉन्ग' }],
  [/\bAmlopres\b/gi, { hi: 'अम्लोप्रेस', mr: 'अम्लोप्रेस' }],
  [/\bStamlo\b/gi, { hi: 'स्टैम्लो', mr: 'स्टॅम्लो' }],
  [/\bAtorva\b/gi, { hi: 'एटोरवा', mr: 'ॲटोर्वा' }],
  [/\bLipicure\b/gi, { hi: 'लिपिक्योर', mr: 'लिपिक्युअर' }],
  [/\bPan\b/gi, { hi: 'पैन', mr: 'पॅन' }],
  [/\bPantocid\b/gi, { hi: 'पैंटोसिड', mr: 'पँटोसिड' }],
  [/\bAzithral\b/gi, { hi: 'एज़िथ्रल', mr: 'अझिथ्रल' }],
  [/\bAzee\b/gi, { hi: 'एज़ी', mr: 'अझी' }],
  [/\bAugmentin\b/gi, { hi: 'ऑगमेंटिन', mr: 'ऑगमेंटिन' }],
  [/\bMoxikind-CV\b/gi, { hi: 'मॉक्सीकाइंड-CV', mr: 'मॉक्सिकाइंड-CV' }],
  [/\bCetzine\b/gi, { hi: 'सेटज़िन', mr: 'सेटझिन' }],
  [/\bOkacet\b/gi, { hi: 'ओकासेट', mr: 'ओकासेट' }],
  [/\bTelma\b/gi, { hi: 'टेल्मा', mr: 'टेल्मा' }],
  [/\bTelmikind\b/gi, { hi: 'टेल्मिकाइंड', mr: 'टेल्मिकाइंड' }],
  [/\bMontair\b/gi, { hi: 'मॉन्टेयर', mr: 'मॉन्टेअर' }],
  [/\bMontek\b/gi, { hi: 'मॉन्टेक', mr: 'मॉन्टेक' }],
  [/\bAsthalin\b/gi, { hi: 'अस्थालिन', mr: 'अस्थालिन' }],
  [/\bVentorlin\b/gi, { hi: 'वेंटोरलिन', mr: 'व्हेंटोरलिन' }],
  [/\bInhaler\b/gi, { hi: 'इन्हेलर', mr: 'इनहेलर' }],
  [/\bLantus SoloStar\b/gi, { hi: 'लैंटस सोलोस्टार', mr: 'लँटस सोलोस्टार' }],
  [/\bBasalog Refill\b/gi, { hi: 'बासालॉग रिफिल', mr: 'बासालॉग रिफिल' }],
  [/\bHuminsulin\b/gi, { hi: 'ह्यूमिन्सुलिन', mr: 'ह्युमिन्सुलिन' }],
  [/\bNovoRapid FlexPen\b/gi, { hi: 'नोवोरैपिड फ्लेक्सपेन', mr: 'नोव्होरॅपिड फ्लेक्सपेन' }],
  [/\bLevipil\b/gi, { hi: 'लेविपिल', mr: 'लेविपिल' }],
  [/\bLevera\b/gi, { hi: 'लेवेरा', mr: 'लेव्हेरा' }],
  [/\bEptoin\b/gi, { hi: 'एप्टोइन', mr: 'एप्टोइन' }],
  [/\bValparin Chrono\b/gi, { hi: 'वैलपारिन क्रोनो', mr: 'व्हॅलपारिन क्रोनो' }],
  [/\bThyronorm\b/gi, { hi: 'थायरोनॉर्म', mr: 'थायरॉनॉर्म' }],
  [/\bEltroxin\b/gi, { hi: 'एल्ट्रॉक्सिन', mr: 'एल्ट्रॉक्सिन' }],
  [/\bSorbitrate\b/gi, { hi: 'सॉर्बिट्रेट', mr: 'सॉर्बिट्रेट' }],
  [/\bEcosprin\b/gi, { hi: 'इकोस्प्रिन', mr: 'इकोस्प्रिन' }],
  [/\bClopilet\b/gi, { hi: 'क्लोपिलेट', mr: 'क्लोपिलेट' }],
  [/\bAscoril LS Syrup\b/gi, { hi: 'एस्कोरिल LS सिरप', mr: 'अ‍ॅस्कोरिल LS सिरप' }],
  [/\bSuspension\b/gi, { hi: 'सस्पेंशन', mr: 'सस्पेंशन' }],
  [/\bSyrup\b/gi, { hi: 'सिरप', mr: 'सिरप' }],
]

const SALT_WORDS: [RegExp, { hi: string; mr: string }][] = [
  [/Paracetamol/gi, { hi: 'पैरासिटामोल', mr: 'पॅरासिटामॉल' }],
  [/Metformin/gi, { hi: 'मेटफॉर्मिन', mr: 'मेटफॉर्मिन' }],
  [/Amlodipine/gi, { hi: 'एम्लोडिपिन', mr: 'अ‍ॅम्लोडिपिन' }],
  [/Atorvastatin/gi, { hi: 'एटोरवास्टेटिन', mr: 'अ‍ॅटोर्वास्टॅटिन' }],
  [/Pantoprazole/gi, { hi: 'पैंटोप्राज़ोल', mr: 'पँटोप्राझोल' }],
  [/Azithromycin/gi, { hi: 'एज़िथ्रोमाइसिन', mr: 'अझिथ्रोमायसिन' }],
  [/Amoxicillin/gi, { hi: 'अमोक्सिसिलिन', mr: 'अमॉक्सिसिलिन' }],
  [/Clavulanic acid/gi, { hi: 'क्लैवुलैनिक एसिड', mr: 'क्लॅव्हुलॅनिक अ‍ॅसिड' }],
  [/Cetirizine/gi, { hi: 'सिटीरिज़िन', mr: 'सिटिरिझिन' }],
  [/Telmisartan/gi, { hi: 'टेल्मिसार्टन', mr: 'टेल्मिसार्टन' }],
  [/Montelukast/gi, { hi: 'मोंटेलुकास्ट', mr: 'मॉन्टेलुकास्ट' }],
  [/Levocetirizine/gi, { hi: 'लेवोसिटीरिज़िन', mr: 'लेव्होसिटिरिझिन' }],
  [/Salbutamol/gi, { hi: 'सालबुटामोल', mr: 'साल्ब्युटामॉल' }],
  [/Insulin glargine/gi, { hi: 'इंसुलिन ग्लार्जीन', mr: 'इन्सुलिन ग्लार्जीन' }],
  [/Human insulin \(regular\)/gi, { hi: 'ह्यूमन इंसुलिन (रेगुलर)', mr: 'ह्युमन इन्सुलिन (रेग्युलर)' }],
  [/Insulin aspart/gi, { hi: 'इंसुलिन एस्पार्ट', mr: 'इन्सुलिन अ‍ॅस्पार्ट' }],
  [/Levetiracetam/gi, { hi: 'लेवेटिरासेटम', mr: 'लेव्हेटिरासेटम' }],
  [/Phenytoin/gi, { hi: 'फ़ेनीटॉइन', mr: 'फेनिटोइन' }],
  [/Sodium valproate/gi, { hi: 'सोडियम वैल्प्रोएट', mr: 'सोडियम व्हॅल्प्रोएट' }],
  [/Levothyroxine/gi, { hi: 'लेवोथायरोक्सिन', mr: 'लेव्होथायरॉक्सिन' }],
  [/Isosorbide dinitrate/gi, { hi: 'आइसोसॉर्बाइड डाइनाइट्रेट', mr: 'आयसोसॉर्बाइड डायनायट्रेट' }],
  [/Aspirin/gi, { hi: 'एस्पिरिन', mr: 'अ‍ॅस्पिरिन' }],
  [/Clopidogrel/gi, { hi: 'क्लोपिडोग्रेल', mr: 'क्लोपिडोग्रेल' }],
]

export function localizeBrand(brand: string, lang: Lang): string {
  if (lang === 'en') return brand
  let out = brand
  for (const [re, map] of BRAND_WORDS) {
    out = out.replace(re, map[lang])
  }
  return out
}

export function localizeSalt(salt: string, lang: Lang): string {
  if (lang === 'en') return salt
  let out = salt
  for (const [re, map] of SALT_WORDS) {
    out = out.replace(re, map[lang])
  }
  return out
}

const LOCATION_WORDS: [RegExp, { hi: string; mr: string }][] = [
  [/\bKalyan West\b/gi, { hi: 'कल्याण पश्चिम', mr: 'कल्याण पश्चिम' }],
  [/\bKalyan East\b/gi, { hi: 'कल्याण पूर्व', mr: 'कल्याण पूर्व' }],
  [/\bKalyan\b/gi, { hi: 'कल्याण', mr: 'कल्याण' }],
  [/\bKhadakpada Circle\b/gi, { hi: 'खडकपाड़ा सर्कल', mr: 'खडकपाडा सर्कल' }],
  [/\bKhadakpada\b/gi, { hi: 'खडकपाड़ा', mr: 'खडकपाडा' }],
  [/\bShivaji Chowk\b/gi, { hi: 'शिवाजी चौक', mr: 'शिवाजी चौक' }],
  [/\bStation Road\b/gi, { hi: 'स्टेशन रोड', mr: 'स्टेशन रोड' }],
  [/\bBirla College Road\b/gi, { hi: 'बिड़ला कॉलेज रोड', mr: 'बिर्ला कॉलेज रोड' }],
  [/\bBirla College\b/gi, { hi: 'बिड़ला कॉलेज', mr: 'बिर्ला कॉलेज' }],
  [/\bMurbad Road\b/gi, { hi: 'मुरबाड रोड', mr: 'मुरबाड रोड' }],
  [/\bSantoshi Mata Road\b/gi, { hi: 'संतोषी माता रोड', mr: 'संतोषी माता रोड' }],
  [/\bSahajanand Chowk\b/gi, { hi: 'सहजानंद चौक', mr: 'सहजानंद चौक' }],
  [/\bAgra Road\b/gi, { hi: 'आगरा रोड', mr: 'आग्रा रोड' }],
  [/\bGandhari Road\b/gi, { hi: 'गांधारी रोड', mr: 'गांधारी रोड' }],
  [/\bAdharwadi\b/gi, { hi: 'आधारवाड़ी', mr: 'आधारवाडी' }],
  [/\bTisgaon Naka\b/gi, { hi: 'तिसगाँव नाका', mr: 'तिसगाव नाका' }],
  [/\bKolsewadi\b/gi, { hi: 'कोलसेवाड़ी', mr: 'कोलसेवाडी' }],
  [/\bChikanghar\b/gi, { hi: 'चिकनघर', mr: 'चिकनघर' }],
  [/\bGanesh Ghat\b/gi, { hi: 'गणेश घाट', mr: 'गणेश घाट' }],
  [/\bRamdaswadi\b/gi, { hi: 'रामदासवाड़ी', mr: 'रामदासवाडी' }],
  [/\bValdhuni Bridge\b/gi, { hi: 'वालधुनी ब्रिज', mr: 'वालधुनी पूल' }],
  [/\bValdhuni\b/gi, { hi: 'वालधुनी', mr: 'वालधुनी' }],
  [/\bDombivli\b/gi, { hi: 'डोंबिवली', mr: 'डोंबिवली' }],
  [/\bThane\b/gi, { hi: 'ठाणे', mr: 'ठाणे' }],
  [/\bMumbai\b/gi, { hi: 'मुंबई', mr: 'मुंबई' }],
  [/\bShop\b/gi, { hi: 'दुकान', mr: 'दुकान' }],
  [/\bopp\.\b/gi, { hi: 'सामने', mr: 'समोर' }],
  [/\bnear\b/gi, { hi: 'पास', mr: 'जवळ' }],
]

const PHARMACY_WORDS: [RegExp, { hi: string; mr: string }][] = [
  [/\bShree Ganesh Medical\b/gi, { hi: 'श्री गणेश मेडिकल', mr: 'श्री गणेश मेडिकल' }],
  [/\bApollo Pharmacy\b/gi, { hi: 'अपोलो फ़ार्मेसी', mr: 'अपोलो फार्मसी' }],
  [/\bLifeline Chemists\b/gi, { hi: 'लाइफ़लाइन केमिस्ट', mr: 'लाइफलाइन केमिस्ट' }],
  [/\bMedPlus\b/gi, { hi: 'मेडप्लस', mr: 'मेडप्लस' }],
  [/\bSai Krupa Medicals\b/gi, { hi: 'साई कृपा मेडिकल्स', mr: 'साई कृपा मेडिकल्स' }],
  [/\bWellness Forever\b/gi, { hi: 'वेलनेस फ़ॉरेवर', mr: 'वेलनेस फॉरएव्हर' }],
  [/\bJai Ambe Chemist\b/gi, { hi: 'जय अम्बे केमिस्ट', mr: 'जय अंबे केमिस्ट' }],
  [/\bNavjeevan Medical Stores\b/gi, { hi: 'नवजीवन मेडिकल स्टोर्स', mr: 'नवजीवन मेडिकल स्टोअर्स' }],
  [/\bOm Sai Pharmacy\b/gi, { hi: 'ओम साई फ़ार्मेसी', mr: 'ओम साई फार्मसी' }],
  [/\bCare Plus Chemists\b/gi, { hi: 'केयर प्लस केमिस्ट', mr: 'केअर प्लस केमिस्ट' }],
  [/\bRugved Medical\b/gi, { hi: 'ऋग्वेद मेडिकल', mr: 'ऋग्वेद मेडिकल' }],
  [/\bHindustan Medical Hall\b/gi, { hi: 'हिंदुस्तान मेडिकल हॉल', mr: 'हिंदुस्तान मेडिकल हॉल' }],
  [/\bPharmacy\b/gi, { hi: 'फ़ार्मेसी', mr: 'फार्मसी' }],
  [/\bMedicals?\b/gi, { hi: 'मेडिकल', mr: 'मेडिकल' }],
  [/\bChemists?\b/gi, { hi: 'केमिस्ट', mr: 'केमिस्ट' }],
]

const TAG_LABELS: Record<string, { hi: string; mr: string }> = {
  home: { hi: 'घर', mr: 'घर' },
  work: { hi: 'कार्यस्थल', mr: 'काम' },
}

export function localizeLocation(text: string, lang: Lang): string {
  if (lang === 'en' || !text) return text
  let out = text
  for (const [re, map] of LOCATION_WORDS) {
    out = out.replace(re, map[lang])
  }
  return out
}

export function localizePharmacyName(name: string, lang: Lang): string {
  if (lang === 'en' || !name) return name
  let out = name
  for (const [re, map] of PHARMACY_WORDS) {
    out = out.replace(re, map[lang])
  }
  for (const [re, map] of LOCATION_WORDS) {
    out = out.replace(re, map[lang])
  }
  return out
}

export function localizeAddressTag(tag: string, lang: Lang): string {
  if (lang === 'en') return tag
  return TAG_LABELS[tag.trim().toLowerCase()]?.[lang] ?? tag
}

