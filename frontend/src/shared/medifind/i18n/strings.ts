/**
 * UI strings for English, Hindi and Marathi.
 * {n} placeholders are filled by t(key, { n }).
 */
export type Lang = 'en' | 'hi' | 'mr'

export const LANGS: { code: Lang; label: string; short: string }[] = [
  { code: 'en', label: 'English', short: 'EN' },
  { code: 'hi', label: 'हिन्दी', short: 'हि' },
  { code: 'mr', label: 'मराठी', short: 'म' },
]

const en = {
  appName: 'Pharmora',
  tagline: 'Find your prescribed medicines at pharmacies near you',
  // nav
  navHome: 'Home', navAlerts: 'Alerts', navReservations: 'Reservations', navProfile: 'Profile',
  // auth
  enterEmail: 'Enter your email address', emailHint: 'We’ll send a 6-digit code to verify it.', emailLabel: 'Email address',
  enterMobile: 'Enter your mobile number', mobileHint: 'We’ll send a 6-digit code to verify it.', mobileLabel: 'Mobile number',
  sendOtp: 'Send code', enterOtp: 'Enter the code', otpSentTo: 'Sent to {n}', otpLabel: '6-digit code', verify: 'Verify', otpWrong: 'That code is not right. Try 123456.', changeEmail: 'Change email', changeNumber: 'Change number', demoOtp: 'Demo code: 123456',
  privacyNote: 'We never share your prescription with anyone except the pharmacy you choose.',
  // location
  locationTitle: 'Find pharmacies near you', locationBody: 'Your location is used only to sort pharmacies by distance. It is not stored with your prescription.', useMyLocation: 'Use my location', orEnterArea: 'Or enter area or pincode', areaPlaceholder: 'e.g. 421301 or Khadakpada', continue: 'Continue', skip: 'Skip for now', locating: 'Finding you…',
  // home
  searchPlaceholder: 'Search by brand or salt', searchLabel: 'Search medicines', uploadRx: 'Upload e-prescription', uploadRxSub: 'PDF, QR or prescription ID', emergency: 'Emergency / critical medicine', emergencySub: 'Open-now pharmacies, nearest first', recentSearches: 'Recent searches', criticalMedicines: 'Critical medicines', changeLocation: 'Change location', noSuggestions: 'No medicines match “{n}”', didYouMean: 'Matches', clear: 'Clear',
  // prescription
  rxTitle: 'Digital prescription', rxIntro: 'Add a digital prescription from your doctor. Photos and handwritten slips aren’t supported.', uploadPdf: 'Upload PDF', scanQr: 'Scan or enter QR code', enterRxId: 'Enter prescription ID', rxIdPlaceholder: 'e.g. RX-2024-1001', load: 'Load', reading: 'Reading prescription…', checkMatches: 'Check that this matches your prescription.', addMedicine: 'Add medicine', remove: 'Remove', findPharmacies: 'Find pharmacies', name: 'Name', strength: 'Strength', form: 'Form', quantity: 'Quantity', duration: 'Duration', medicinesCount: '{n} medicines', qrPlaceholder: 'Paste QR text', noItems: 'No medicines yet. Add one to search.',
  // results
  results: 'Pharmacies', map: 'Map', list: 'List', openNow: 'Open now', hasAll: 'Has all items', withinKm: 'Within {n} km', anyDistance: 'Any distance', sortBy: 'Sort by', sortBest: 'Best match', sortDistance: 'Distance', sortConfidence: 'Stock confidence', hasXofY: 'Has {n} items', open: 'Open', closed: 'Closed', updated: 'updated {n}', notFound: 'Not found nearby', notFoundBody: 'None of the pharmacies within reach report this in stock right now.', notifyMe: 'Notify me when available', seeSubstitutes: 'See substitutes', errorTitle: 'Couldn’t load pharmacies', errorBody: 'Please try again in a moment.', offlineTitle: 'You’re offline', offlineBody: 'Connect to the internet to see live availability.', retry: 'Try again', bestPharmacy: 'See best single pharmacy', viewDetails: 'View details', filters: 'Filters', resultsCount: '{n} pharmacies',
  // status
  inStock: 'In stock', low: 'Low stock', out: 'Out of stock', confHigh: 'High confidence', confMedium: 'Medium confidence', confLow: 'Low confidence',
  // pharmacy detail
  timings: 'Timings', open24h: 'Open 24 hours', call: 'Call', directions: 'Directions', reserve: 'Reserve items', yourMedicines: 'Your medicines', reportAvailability: 'Report availability', reportThanks: 'Thanks — your report helps others.', status: 'Status', lastUpdated: 'Last updated',
  // best
  bestTitle: 'Best pharmacy for you', bestAll: 'Has everything on your list', bestSome: 'Has {n} of your medicines', missingHere: 'Not available here', getItElsewhere: 'Get it nearby', noneElsewhere: 'Not in stock anywhere nearby',
  // substitutes
  substitutesTitle: 'Same-salt options', substituteNotice: 'Same salt option. Confirm with your pharmacist or doctor before switching.', restrictedNotice: 'Please ask your doctor or pharmacist about alternatives.', restrictedWhy: 'Medicines like this one need careful dosing, so we don’t list alternatives.', availableAt: 'In stock at {n} pharmacies', nearestAt: 'nearest {n}', notAvailableNearby: 'Not in stock nearby', checkAvailability: 'Check availability', noSubstitutes: 'No same-salt options found', noSubstitutesBody: 'There is no other brand with the same salt, strength and form.', originalMedicine: 'You searched for',
  // reserve
  reserveTitle: 'Reserve items', selectItems: 'Select items to hold', pickupWindow: 'Pickup within', mins: '{n} min', confirmReserve: 'Request hold', reserveNote: 'The pharmacy holds the items for you. You pay at the counter. No payment needed now.', requested: 'Requested', confirmed: 'Confirmed', ready: 'Ready for pickup', expired: 'Expired', cancelled: 'Cancelled', waitingPharmacy: 'Waiting for the pharmacy to confirm…', holdUntil: 'Held until {n}', cancelHold: 'Cancel hold', done: 'Done', viewReservations: 'View my reservations',
  // reservations
  reservationsTitle: 'Reservations', active: 'Active', past: 'Past', noReservations: 'No reservations yet', noReservationsBody: 'Reserve items from a pharmacy and they’ll show here.', items: '{n} items',
  // feedback
  wasAvailable: 'Was it available?', yes: 'Yes', no: 'No', partly: 'Partly', optionalNote: 'Add a note (optional)', submit: 'Submit', thanks: 'Thank you for your feedback', giveFeedback: 'Tell us how it went',
  // alerts
  alertsTitle: 'Alerts', createAlert: 'Create alert', alertMedicine: 'Medicine', alertRadius: 'Within', noAlerts: 'No alerts', noAlertsBody: 'Get notified when an unavailable medicine is back in stock nearby.', backInStock: 'Back in stock', backInStockBody: '{n} is now available', deleteAlert: 'Delete alert', alertCreated: 'Alert created', watching: 'Watching within {n} km',
  // profile
  profileTitle: 'Profile', savedAddresses: 'Saved addresses', language: 'Language', notifications: 'Notifications', notifStock: 'Back-in-stock alerts', notifReservation: 'Reservation updates', history: 'History', searchHistory: 'Searches', rxHistory: 'Prescriptions', deleteData: 'Delete my data', deleteConfirm: 'This removes your searches, prescriptions, alerts and reservations from this device.', deleted: 'Your data was deleted', privacy: 'Privacy', disclaimerTitle: 'Disclaimer', help: 'Help', signedInAs: 'Signed in as', cancel: 'Cancel', delete: 'Delete',
  // emergency
  emergencyTitle: 'Emergency mode', emergencySearch: 'Which medicine do you need?', emergencyPlaceholder: 'Insulin, inhaler, Levipil…', exitEmergency: 'Exit', emergencyHint: 'Showing only pharmacies open now, nearest first.', callNow: 'Call now',
  // general
  disclaimer: 'Availability is an estimate. Medical advice and dispensing are by your doctor and pharmacist.', back: 'Back', loading: 'Loading', minAgo: '{n} min ago', hrAgo: '{n} hr ago', justNow: 'just now', km: '{n} km',
}

export type StringKey = keyof typeof en

const hi: Record<StringKey, string> = {
  appName: 'फ़ार्मोरा',
  tagline: 'अपनी डॉक्टर द्वारा लिखी दवाइयाँ पास की फ़ार्मेसी में खोजें',
  navHome: 'होम', navAlerts: 'अलर्ट', navReservations: 'आरक्षण', navProfile: 'प्रोफ़ाइल',
  enterEmail: 'अपना ईमेल पता डालें', emailHint: 'पुष्टि के लिए हम 6 अंकों का कोड भेजेंगे।', emailLabel: 'ईमेल पता',
  enterMobile: 'अपना मोबाइल नंबर डालें', mobileHint: 'पुष्टि के लिए हम 6 अंकों का कोड भेजेंगे।', mobileLabel: 'मोबाइल नंबर',
  sendOtp: 'कोड भेजें', enterOtp: 'कोड डालें', otpSentTo: '{n} पर भेजा गया', otpLabel: '6 अंकों का कोड', verify: 'पुष्टि करें', otpWrong: 'कोड सही नहीं है। 123456 आज़माएँ।', changeEmail: 'ईमेल बदलें', changeNumber: 'नंबर बदलें', demoOtp: 'डेमो कोड: 123456',
  privacyNote: 'हम आपका पर्चा आपकी चुनी हुई फ़ार्मेसी के अलावा किसी से साझा नहीं करते।',
  locationTitle: 'पास की फ़ार्मेसी खोजें', locationBody: 'आपकी लोकेशन केवल दूरी के अनुसार फ़ार्मेसी दिखाने के लिए है। इसे आपके पर्चे के साथ सेव नहीं किया जाता।', useMyLocation: 'मेरी लोकेशन इस्तेमाल करें', orEnterArea: 'या इलाका / पिनकोड डालें', areaPlaceholder: 'जैसे 421301 या खडकपाड़ा', continue: 'आगे बढ़ें', skip: 'अभी छोड़ें', locating: 'लोकेशन ढूँढ रहे हैं…',
  searchPlaceholder: 'ब्रांड या साल्ट से खोजें (जैसे डोलो, पैरासिटामोल)', searchLabel: 'दवा खोजें', uploadRx: 'ई-पर्चा अपलोड करें', uploadRxSub: 'PDF, QR या पर्चा ID', emergency: 'आपातकालीन / ज़रूरी दवा', emergencySub: 'अभी खुली फ़ार्मेसी, सबसे पास पहले', recentSearches: 'हाल की खोजें', criticalMedicines: 'ज़रूरी दवाइयाँ', changeLocation: 'लोकेशन बदलें', noSuggestions: '“{n}” से कोई दवा नहीं मिली', didYouMean: 'मिलती-जुलती दवाइयाँ', clear: 'साफ़ करें',
  rxTitle: 'डिजिटल पर्चा', rxIntro: 'डॉक्टर का डिजिटल पर्चा जोड़ें। फ़ोटो या हाथ से लिखे पर्चे समर्थित नहीं हैं।', uploadPdf: 'PDF अपलोड करें', scanQr: 'QR स्कैन करें या डालें', enterRxId: 'पर्चा ID डालें', rxIdPlaceholder: 'जैसे RX-2024-1001', load: 'लोड करें', reading: 'पर्चा पढ़ रहे हैं…', checkMatches: 'जाँच लें कि यह आपके पर्चे से मेल खाता है।', addMedicine: 'दवा जोड़ें', remove: 'हटाएँ', findPharmacies: 'फ़ार्मेसी खोजें', name: 'नाम', strength: 'मात्रा', form: 'रूप', quantity: 'संख्या', duration: 'अवधि', medicinesCount: '{n} दवाइयाँ', qrPlaceholder: 'QR टेक्स्ट पेस्ट करें', noItems: 'अभी कोई दवा नहीं। खोजने के लिए एक जोड़ें।',
  results: 'फ़ार्मेसी', map: 'नक्शा', list: 'सूची', openNow: 'अभी खुला', hasAll: 'सभी दवाइयाँ', withinKm: '{n} किमी के अंदर', anyDistance: 'कोई भी दूरी', sortBy: 'क्रम', sortBest: 'सबसे उपयुक्त', sortDistance: 'दूरी', sortConfidence: 'स्टॉक भरोसा', hasXofY: '{n} उपलब्ध', open: 'खुला', closed: 'बंद', updated: '{n} अपडेट', notFound: 'पास में नहीं मिला', notFoundBody: 'अभी पास की किसी फ़ार्मेसी में यह स्टॉक में नहीं है।', notifyMe: 'उपलब्ध होने पर बताएँ', seeSubstitutes: 'विकल्प देखें', errorTitle: 'फ़ार्मेसी लोड नहीं हो सकीं', errorBody: 'कृपया थोड़ी देर में फिर कोशिश करें।', offlineTitle: 'आप ऑफ़लाइन हैं', offlineBody: 'लाइव उपलब्धता देखने के लिए इंटरनेट से जुड़ें।', retry: 'फिर कोशिश करें', bestPharmacy: 'सबसे अच्छी एक फ़ार्मेसी देखें', viewDetails: 'विवरण देखें', filters: 'फ़िल्टर', resultsCount: '{n} फ़ार्मेसी',
  inStock: 'स्टॉक में', low: 'कम स्टॉक', out: 'स्टॉक खत्म', confHigh: 'ज़्यादा भरोसा', confMedium: 'मध्यम भरोसा', confLow: 'कम भरोसा',
  timings: 'समय', open24h: '24 घंटे खुला', call: 'कॉल करें', directions: 'रास्ता', reserve: 'दवा रिज़र्व करें', yourMedicines: 'आपकी दवाइयाँ', reportAvailability: 'उपलब्धता बताएँ', reportThanks: 'धन्यवाद — आपकी रिपोर्ट दूसरों की मदद करती है।', status: 'स्थिति', lastUpdated: 'आखिरी अपडेट',
  bestTitle: 'आपके लिए सबसे अच्छी फ़ार्मेसी', bestAll: 'आपकी सूची की सारी दवाइयाँ हैं', bestSome: 'आपकी {n} दवाइयाँ उपलब्ध हैं', missingHere: 'यहाँ उपलब्ध नहीं', getItElsewhere: 'पास में यहाँ मिलेगी', noneElsewhere: 'पास में कहीं स्टॉक नहीं',
  substitutesTitle: 'समान साल्ट विकल्प', substituteNotice: 'समान साल्ट विकल्प। बदलने से पहले अपने फ़ार्मासिस्ट या डॉक्टर से पुष्टि करें।', restrictedNotice: 'विकल्पों के बारे में कृपया अपने डॉक्टर या फ़ार्मासिस्ट से पूछें।', restrictedWhy: 'इस तरह की दवाइयों में सटीक खुराक ज़रूरी होती है, इसलिए हम विकल्प नहीं दिखाते।', availableAt: '{n} फ़ार्मेसी में स्टॉक', nearestAt: 'सबसे पास {n}', notAvailableNearby: 'पास में स्टॉक नहीं', checkAvailability: 'उपलब्धता देखें', noSubstitutes: 'कोई समान साल्ट विकल्प नहीं मिला', noSubstitutesBody: 'इसी साल्ट, मात्रा और रूप में कोई दूसरा ब्रांड उपलब्ध नहीं है।', originalMedicine: 'आपने खोजा',
  reserveTitle: 'दवा रिज़र्व करें', selectItems: 'रखवाने के लिए दवा चुनें', pickupWindow: 'इतने समय में लेंगे', mins: '{n} मिनट', confirmReserve: 'होल्ड का अनुरोध करें', reserveNote: 'फ़ार्मेसी आपके लिए दवा रखती है। भुगतान काउंटर पर करना होगा। अभी कोई भुगतान नहीं।', requested: 'अनुरोध भेजा', confirmed: 'पुष्टि हुई', ready: 'लेने के लिए तैयार', expired: 'समय खत्म', cancelled: 'रद्द', waitingPharmacy: 'फ़ार्मेसी की पुष्टि का इंतज़ार…', holdUntil: '{n} तक सुरक्षित', cancelHold: 'होल्ड रद्द करें', done: 'हो गया', viewReservations: 'मेरे आरक्षण देखें',
  reservationsTitle: 'आरक्षण', active: 'चालू', past: 'पुराने', noReservations: 'अभी कोई आरक्षण नहीं', noReservationsBody: 'किसी फ़ार्मेसी से दवा रिज़र्व करें, वह यहाँ दिखेगी।', items: '{n} दवाइयाँ',
  wasAvailable: 'क्या दवा मिली?', yes: 'हाँ', no: 'नहीं', partly: 'कुछ', optionalNote: 'नोट जोड़ें (वैकल्पिक)', submit: 'भेजें', thanks: 'आपकी राय के लिए धन्यवाद', giveFeedback: 'बताएँ कैसा रहा',
  alertsTitle: 'अलर्ट', createAlert: 'अलर्ट बनाएँ', alertMedicine: 'दवा', alertRadius: 'दूरी', noAlerts: 'कोई अलर्ट नहीं', noAlertsBody: 'जब कोई अनुपलब्ध दवा पास में फिर से स्टॉक में आए तो सूचना पाएँ।', backInStock: 'फिर से स्टॉक में', backInStockBody: '{n} अब उपलब्ध है', deleteAlert: 'अलर्ट हटाएँ', alertCreated: 'अलर्ट बन गया', watching: '{n} किमी के अंदर नज़र',
  profileTitle: 'प्रोफ़ाइल', savedAddresses: 'सेव पते', language: 'भाषा', notifications: 'सूचनाएँ', notifStock: 'स्टॉक वापसी अलर्ट', notifReservation: 'आरक्षण अपडेट', history: 'इतिहास', searchHistory: 'खोजें', rxHistory: 'पर्चे', deleteData: 'मेरा डेटा हटाएँ', deleteConfirm: 'इससे इस डिवाइस से आपकी खोजें, पर्चे, अलर्ट और आरक्षण हट जाएँगे।', deleted: 'आपका डेटा हटा दिया गया', privacy: 'गोपनीयता', disclaimerTitle: 'अस्वीकरण', help: 'मदद', signedInAs: 'साइन इन', cancel: 'रद्द करें', delete: 'हटाएँ',
  emergencyTitle: 'आपातकालीन मोड', emergencySearch: 'आपको कौन-सी दवा चाहिए?', emergencyPlaceholder: 'इंसुलिन, इन्हेलर, लेविपिल…', exitEmergency: 'बाहर', emergencyHint: 'केवल अभी खुली फ़ार्मेसी, सबसे पास पहले।', callNow: 'अभी कॉल करें',
  disclaimer: 'उपलब्धता एक अनुमान है। चिकित्सा सलाह और दवा देना आपके डॉक्टर और फ़ार्मासिस्ट का काम है।', back: 'वापस', loading: 'लोड हो रहा है', minAgo: '{n} मिनट पहले', hrAgo: '{n} घंटे पहले', justNow: 'अभी', km: '{n} किमी',
}

const mr: Record<StringKey, string> = {
  appName: 'फार्मोरा',
  tagline: 'डॉक्टरांनी लिहिलेली औषधे जवळच्या फार्मसीत शोधा',
  navHome: 'होम', navAlerts: 'सूचना', navReservations: 'आरक्षण', navProfile: 'प्रोफाइल',
  enterEmail: 'तुमचा ईमेल पत्ता टाका', emailHint: 'पडताळणीसाठी आम्ही 6 अंकी कोड पाठवू.', emailLabel: 'ईमेल पत्ता',
  enterMobile: 'तुमचा मोबाईल नंबर टाका', mobileHint: 'पडताळणीसाठी आम्ही 6 अंकी कोड पाठवू.', mobileLabel: 'मोबाईल नंबर',
  sendOtp: 'कोड पाठवा', enterOtp: 'कोड टाका', otpSentTo: '{n} वर पाठवला', otpLabel: '6 अंकी कोड', verify: 'पडताळा', otpWrong: 'कोड चुकीचा आहे. 123456 वापरून पाहा.', changeEmail: 'ईमेल बदला', changeNumber: 'नंबर बदला', demoOtp: 'डेमो कोड: 123456',
  privacyNote: 'तुम्ही निवडलेल्या फार्मसीशिवाय आम्ही तुमचे प्रिस्क्रिप्शन कोणालाही देत नाही.',
  locationTitle: 'जवळच्या फार्मसी शोधा', locationBody: 'तुमचे लोकेशन फक्त अंतरानुसार फार्मसी दाखवण्यासाठी वापरले जाते.', useMyLocation: 'माझे लोकेशन वापरा', orEnterArea: 'किंवा परिसर / पिनकोड टाका', areaPlaceholder: 'उदा. 421301 किंवा खडकपाडा', continue: 'पुढे', skip: 'आत्ता नको', locating: 'लोकेशन शोधत आहोत…',
  searchPlaceholder: 'ब्रँड किंवा सॉल्टने शोधा (उदा. डोलो, पॅरासिटामॉल)', searchLabel: 'औषध शोधा', uploadRx: 'ई-प्रिस्क्रिप्शन अपलोड करा', uploadRxSub: 'PDF, QR किंवा प्रिस्क्रिप्शन ID', emergency: 'आपत्कालीन / अत्यावश्यक औषध', emergencySub: 'आत्ता उघड्या फार्मसी, जवळची आधी', recentSearches: 'अलीकडील शोध', criticalMedicines: 'अत्यावश्यक औषधे', changeLocation: 'लोकेशन बदला', noSuggestions: '“{n}” साठी कोणतेही औषध सापडले नाही', didYouMean: 'जुळणारी औषधे', clear: 'साफ करा',
  rxTitle: 'डिजिटल प्रिस्क्रिप्शन', rxIntro: 'डॉक्टरांचे डिजिटल प्रिस्क्रिप्शन जोडा. फोटो किंवा हस्तलिखित चालणार नाहीत.', uploadPdf: 'PDF अपलोड करा', scanQr: 'QR स्कॅन करा किंवा टाका', enterRxId: 'प्रिस्क्रिप्शन ID टाका', rxIdPlaceholder: 'उदा. RX-2024-1001', load: 'लोड करा', reading: 'प्रिस्क्रिप्शन वाचत आहोत…', checkMatches: 'हे तुमच्या प्रिस्क्रिप्शनशी जुळते का ते तपासा.', addMedicine: 'औषध जोडा', remove: 'काढा', findPharmacies: 'फार्मसी शोधा', name: 'नाव', strength: 'प्रमाण', form: 'प्रकार', quantity: 'संख्या', duration: 'कालावधी', medicinesCount: '{n} औषधे', qrPlaceholder: 'QR मजकूर पेस्ट करा', noItems: 'अजून कोणतेही औषध नाही. शोधण्यासाठी एक जोडा.',
  results: 'फार्मसी', map: 'नकाशा', list: 'यादी', openNow: 'आत्ता उघडे', hasAll: 'सर्व औषधे', withinKm: '{n} किमी आत', anyDistance: 'कोणतेही अंतर', sortBy: 'क्रम', sortBest: 'सर्वोत्तम', sortDistance: 'अंतर', sortConfidence: 'स्टॉक विश्वास', hasXofY: '{n} उपलब्ध', open: 'उघडे', closed: 'बंद', updated: '{n} अपडेट', notFound: 'जवळपास मिळाले नाही', notFoundBody: 'सध्या जवळच्या कोणत्याही फार्मसीत हे स्टॉकमध्ये नाही.', notifyMe: 'उपलब्ध झाल्यावर कळवा', seeSubstitutes: 'पर्याय पाहा', errorTitle: 'फार्मसी लोड झाल्या नाहीत', errorBody: 'थोड्या वेळाने पुन्हा प्रयत्न करा.', offlineTitle: 'तुम्ही ऑफलाइन आहात', offlineBody: 'थेट उपलब्धता पाहण्यासाठी इंटरनेटशी जोडा.', retry: 'पुन्हा प्रयत्न करा', bestPharmacy: 'सर्वोत्तम एक फार्मसी पाहा', viewDetails: 'तपशील पाहा', filters: 'फिल्टर', resultsCount: '{n} फार्मसी',
  inStock: 'स्टॉकमध्ये', low: 'कमी स्टॉक', out: 'स्टॉक संपला', confHigh: 'जास्त विश्वास', confMedium: 'मध्यम विश्वास', confLow: 'कमी विश्वास',
  timings: 'वेळ', open24h: '24 तास उघडे', call: 'कॉल करा', directions: 'मार्ग', reserve: 'औषधे राखून ठेवा', yourMedicines: 'तुमची औषधे', reportAvailability: 'उपलब्धता कळवा', reportThanks: 'धन्यवाद — तुमचा अहवाल इतरांना मदत करतो.', status: 'स्थिती', lastUpdated: 'शेवटचे अपडेट',
  bestTitle: 'तुमच्यासाठी सर्वोत्तम फार्मसी', bestAll: 'तुमच्या यादीतील सर्व औषधे आहेत', bestSome: 'तुमची {n} औषधे उपलब्ध आहेत', missingHere: 'इथे उपलब्ध नाही', getItElsewhere: 'जवळपास इथे मिळेल', noneElsewhere: 'जवळपास कुठेही स्टॉक नाही',
  substitutesTitle: 'समान सॉल्ट पर्याय', substituteNotice: 'समान सॉल्ट पर्याय. बदलण्यापूर्वी फार्मासिस्ट किंवा डॉक्टरांशी खात्री करा.', restrictedNotice: 'पर्यायांबद्दल कृपया डॉक्टर किंवा फार्मासिस्टना विचारा.', restrictedWhy: 'अशा औषधांसाठी अचूक डोस आवश्यक असतो, म्हणून आम्ही पर्याय दाखवत नाही.', availableAt: '{n} फार्मसीत स्टॉक', nearestAt: 'जवळचे {n}', notAvailableNearby: 'जवळपास स्टॉक नाही', checkAvailability: 'उपलब्धता पाहा', noSubstitutes: 'समान सॉल्ट पर्याय सापडले नाहीत', noSubstitutesBody: 'त्याच सॉल्ट, प्रमाण आणि प्रकारातील दुसरा ब्रँड उपलब्ध नाही.', originalMedicine: 'तुम्ही शोधले',
  reserveTitle: 'औषधे राखून ठेवा', selectItems: 'राखून ठेवायची औषधे निवडा', pickupWindow: 'इतक्या वेळात घेऊ', mins: '{n} मिनिटे', confirmReserve: 'होल्डची विनंती करा', reserveNote: 'फार्मसी तुमच्यासाठी औषधे राखून ठेवते. पैसे काउंटरवर द्यायचे आहेत. आत्ता पैसे द्यायचे नाहीत.', requested: 'विनंती केली', confirmed: 'निश्चित', ready: 'घेण्यास तयार', expired: 'मुदत संपली', cancelled: 'रद्द', waitingPharmacy: 'फार्मसीच्या खात्रीची वाट…', holdUntil: '{n} पर्यंत राखीव', cancelHold: 'होल्ड रद्द करा', done: 'झाले', viewReservations: 'माझी आरक्षणे पाहा',
  reservationsTitle: 'आरक्षणे', active: 'चालू', past: 'जुनी', noReservations: 'अजून आरक्षण नाही', noReservationsBody: 'फार्मसीतून औषधे राखून ठेवा, ती इथे दिसतील.', items: '{n} औषधे',
  wasAvailable: 'औषध मिळाले का?', yes: 'हो', no: 'नाही', partly: 'काही', optionalNote: 'नोंद जोडा (ऐच्छिक)', submit: 'पाठवा', thanks: 'तुमच्या अभिप्रायाबद्दल धन्यवाद', giveFeedback: 'कसे झाले ते सांगा',
  alertsTitle: 'सूचना', createAlert: 'सूचना तयार करा', alertMedicine: 'औषध', alertRadius: 'अंतर', noAlerts: 'सूचना नाहीत', noAlertsBody: 'अनुपलब्ध औषध जवळपास पुन्हा स्टॉकमध्ये आल्यावर कळवले जाईल.', backInStock: 'पुन्हा स्टॉकमध्ये', backInStockBody: '{n} आता उपलब्ध आहे', deleteAlert: 'सूचना हटवा', alertCreated: 'सूचना तयार झाली', watching: '{n} किमी आत लक्ष',
  profileTitle: 'प्रोफाइल', savedAddresses: 'जतन पत्ते', language: 'भाषा', notifications: 'सूचना', notifStock: 'स्टॉक परत आल्याच्या सूचना', notifReservation: 'आरक्षण अपडेट्स', history: 'इतिहास', searchHistory: 'शोध', rxHistory: 'प्रिस्क्रिप्शन', deleteData: 'माझा डेटा हटवा', deleteConfirm: 'यामुळे तुमचे शोध, प्रिस्क्रिप्शन, सूचना आणि आरक्षणे या डिव्हाइसवरून हटवली जातील.', deleted: 'तुमचा डेटा हटवला', privacy: 'गोपनीयता', disclaimerTitle: 'अस्वीकरण', help: 'मदत', signedInAs: 'साइन इन', cancel: 'रद्द करा', delete: 'हटवा',
  emergencyTitle: 'आपत्कालीन मोड', emergencySearch: 'तुम्हाला कोणते औषध हवे?', emergencyPlaceholder: 'इन्सुलिन, इनहेलर, लेविपिल…', exitEmergency: 'बाहेर', emergencyHint: 'फक्त आत्ता उघड्या फार्मसी, जवळची आधी.', callNow: 'आत्ता कॉल करा',
  disclaimer: 'उपलब्धता हा अंदाज आहे. वैद्यकीय सल्ला आणि औषध देणे हे डॉक्टर व फार्मासिस्टचे काम आहे.', back: 'मागे', loading: 'लोड होत आहे', minAgo: '{n} मिनिटांपूर्वी', hrAgo: '{n} तासांपूर्वी', justNow: 'आत्ताच', km: '{n} किमी',
}

export const STRINGS: Record<Lang, Record<StringKey, string>> = { en, hi, mr }
export const FALLBACK = en
