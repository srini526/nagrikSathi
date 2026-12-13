import type { ApplicantField, AssessmentStatus, Language } from './contracts'

export const languageNames = { en: 'English', mr: 'मराठी', hi: 'हिन्दी' }
export const locales = { en: 'en-IN', mr: 'mr-IN', hi: 'hi-IN' }

export function initialLanguage(browserLanguage: string): Language {
  const language = browserLanguage.toLowerCase().split('-')[0]
  return language === 'mr' || language === 'hi' ? language : 'en'
}

export function readPreference(key: 'language' | 'largerText'): string | null {
  try { return localStorage.getItem('nagriksaathi.' + key) } catch { return null }
}

export function savePreference(key: 'language' | 'largerText', value: string) {
  try { localStorage.setItem('nagriksaathi.' + key, value) } catch { /* Browser storage is optional. */ }
}

type Translation = readonly [english: string, marathi: string, hindi: string]

export const copy = {
  skip: ['Skip to main content', 'मुख्य भागाकडे जा', 'मुख्य सामग्री पर जाएँ'],
  tagline: ['Speak. Understand. Access.', 'बोला. समजून घ्या. लाभ मिळवा.', 'बोलें। समझें। लाभ पाएँ।'],
  language: ['Language', 'भाषा', 'भाषा'],
  home: ['NagrikSaathi home', 'NagrikSaathi मुख्यपृष्ठ', 'NagrikSaathi मुखपृष्ठ'],
  resume: ['Resume conversation', 'संवाद पुढे सुरू करा', 'बातचीत जारी रखें'],
  continuousVoice: ['Continuous voice', 'सलग आवाजातील संवाद', 'लगातार आवाज़ से बातचीत'],
  startContinuous: ['Start conversation', 'संवाद सुरू करा', 'बातचीत शुरू करें'],
  interruptContinuous: ['Interrupt and speak', 'उत्तर थांबवून बोला', 'जवाब रोककर बोलें'],
  endContinuous: ['End voice conversation', 'आवाजातील संवाद संपवा', 'आवाज़ से बातचीत समाप्त करें'],
  manualVoice: ['Switch to tap-to-talk', 'टॅप करून बोलण्याकडे जा', 'टैप करके बोलें'],
  loopPaused: ['Continuous voice paused. Start when you’re ready.', 'सलग संवाद थांबला आहे. तयार झाल्यावर सुरू करा.', 'लगातार बातचीत रुकी है। तैयार होने पर शुरू करें।'],
  loopStopped: ['Continuous voice ended.', 'सलग संवाद संपला.', 'लगातार बातचीत समाप्त हुई।'],
  loopSilence: ['No clear speech was heard. Start again or use tap-to-talk.', 'स्पष्ट आवाज ऐकू आला नाही. पुन्हा सुरू करा किंवा टॅप करून बोला.', 'स्पष्ट आवाज़ सुनाई नहीं दी। फिर शुरू करें या टैप करके बोलें।'],
  loopLimit: ['The five-minute voice conversation ended. You can start again.', 'पाच मिनिटांचा आवाजातील संवाद संपला. पुन्हा सुरू करू शकता.', 'पाँच मिनट की आवाज़ वाली बातचीत समाप्त हुई। आप फिर शुरू कर सकते हैं।'],
  loopReview: ['Confirm the transcript to continue. Personal details always need your approval.', 'पुढे जाण्यासाठी मजकूर तपासून पाठवा. वैयक्तिक माहितीला तुमची पुष्टी आवश्यक आहे.', 'आगे बढ़ने के लिए लिखे हुए शब्द जाँचकर भेजें। निजी जानकारी के लिए आपकी पुष्टि ज़रूरी है।'],
  microphone: ['Microphone', 'मायक्रोफोन', 'माइक्रोफ़ोन'],
  speakingNow: ['Speaking…', 'बोलत आहे…', 'बोल रहे हैं…'],
  understanding: ['Understanding your question…', 'तुमचा प्रश्न समजून घेत आहे…', 'आपका सवाल समझ रहे हैं…'],
  turnError: ['Ready when you are', 'तुम्ही तयार झाल्यावर पुन्हा सुरू करा', 'तैयार होने पर फिर शुरू करें'],
  quickActions: ['Quick actions', 'झटपट कृती', 'त्वरित विकल्प'],
  recommendationAction: ['Recommended schemes', 'सुचवलेल्या योजना', 'सुझाई गई योजनाएँ'],
  recommendationCommand: ['Show my recommendations', 'योजना दाखवा', 'योजनाएं दिखाओ'],
  eligibilityCommand: ['Explain my eligibility', 'माझी पात्रता दाखवा', 'मेरी पात्रता बताओ'],
  documentsCommand: ['Show my documents', 'कागदपत्रे दाखवा', 'ज़रूरी दस्तावेज दिखाओ'],
  applyCommand: ['Where do I apply?', 'अर्ज कुठे करायचा?', 'आवेदन कहाँ करें?'],
  applicantCommand: ['Show my information', 'माझी माहिती दाखवा', 'मेरी जानकारी दिखाओ'],
  progressTitle: ['Applicant progress', 'अर्जदाराच्या माहितीची स्थिती', 'आवेदक की जानकारी की स्थिति'],
  progressConfirmed: ['Confirmed', 'पुष्टी झाली', 'पुष्टि हो गई'],
  progressNeeded: ['Still needed', 'अजून हवी', 'अभी ज़रूरी'],
  selectedScheme: ['Selected scheme', 'निवडलेली योजना', 'चुनी गई योजना'],
  voiceMode: ['Voice conversation', 'बोलून संवाद', 'आवाज़ से बातचीत'],
  backHome: ['Back to welcome', 'स्वागत पानावर जा', 'स्वागत पृष्ठ पर जाएँ'],
  openText: ['Open text conversation', 'लिखित संवाद उघडा', 'लिखित बातचीत खोलें'],
  showEvidence: ['View scheme details', 'योजनेचा तपशील पाहा', 'योजना का विवरण देखें'],
  fasterVoice: ['Send simple voice questions after a 5-second review', 'सोपे बोललेले प्रश्न ५ सेकंद तपासून आपोआप पाठवा', 'आवाज़ में पूछे गए सरल सवाल ५ सेकंड की समीक्षा के बाद अपने आप भेजें'],
  sendingSoon: ['Sending in', 'पाठवायला उरले', 'भेजने में बाकी'],
  seconds: ['seconds', 'सेकंद', 'सेकंड'],
  keepReviewing: ['Keep reviewing', 'तपासणी सुरू ठेवा', 'समीक्षा जारी रखें'],
  confirmNew: ['Start a new conversation?', 'नवीन संवाद सुरू करायचा?', 'नई बातचीत शुरू करें?'],
  resetNote: ['This clears the current conversation and applicant details.', 'यामुळे सध्याचा संवाद आणि अर्जदाराची माहिती हटवली जाईल.', 'इससे मौजूदा बातचीत और आवेदक की जानकारी हट जाएगी।'],
  newChat: ['New conversation', 'नवीन संवाद', 'नई बातचीत'],
  settings: ['Settings and privacy', 'सेटिंग्ज आणि गोपनीयता', 'सेटिंग्स और गोपनीयता'],
  largerText: ['Larger text', 'मोठा मजकूर', 'बड़े अक्षर'],
  close: ['Close', 'बंद करा', 'बंद करें'],
  greeting: ['Namaste, how can we help?', 'नमस्कार, कशी मदत करू?', 'नमस्ते, हम कैसे मदद करें?'],
  introduction: ['Find Maharashtra pension schemes, check who may qualify, and get help with documents and applications.', 'महाराष्ट्रातील पेन्शन योजना शोधा, कोण पात्र ठरू शकते ते तपासा आणि कागदपत्रे व अर्जासाठी मार्गदर्शन मिळवा.', 'महाराष्ट्र की पेंशन योजनाएँ खोजें, देखें कौन पात्र हो सकता है और दस्तावेज़ों व आवेदन के लिए मदद पाएँ।'],
  voiceTitle: ['Ask by voice', 'बोलून विचारा', 'बोलकर पूछें'],
  listenGuide: ['Listen to instructions', 'सूचना ऐका', 'निर्देश सुनें'],
  stopGuide: ['Stop instructions', 'सूचना थांबवा', 'निर्देश रोकें'],
  voiceIntro: ['Tap the microphone, ask your question, then tap again to finish.', 'मायक्रोफोन दाबून प्रश्न विचारा. बोलून झाल्यावर पुन्हा दाबा.', 'माइक्रोफ़ोन दबाकर सवाल पूछें। बोलना पूरा हो जाए तो फिर दबाएँ।'],
  consent: ['Allow Sarvam AI to process my recording.', 'माझे ध्वनिमुद्रण सारवम एआयला पाठवण्यास माझी संमती आहे.', 'मैं अपनी रिकॉर्डिंग सारवम एआई को भेजने की अनुमति देता/देती हूँ।'],
  consentFirst: ['Select the consent box to use the microphone.', 'मायक्रोफोन वापरण्यासाठी संमतीचा चौकोन निवडा.', 'माइक्रोफ़ोन इस्तेमाल करने के लिए सहमति वाला बॉक्स चुनें।'],
  privacy: ['Leave out Aadhaar numbers, OTPs and bank details. Recordings and conversation data are processed in memory.', 'आधार क्रमांक, ओटीपी आणि बँक तपशील सांगू नका. ध्वनिमुद्रण आणि संवादातील माहिती तात्पुरती हाताळली जाते.', 'आधार नंबर, ओटीपी और बैंक की जानकारी साझा न करें। रिकॉर्डिंग और बातचीत की जानकारी अस्थायी रूप से प्रोसेस होती है।'],
  privacyShort: ['Keep Aadhaar, OTPs and bank details private.', 'आधार क्रमांक, ओटीपी आणि बँक तपशील सांगू नका.', 'आधार नंबर, ओटीपी और बैंक की जानकारी साझा न करें।'],
  preliminary: ['NagrikSaathi offers preliminary guidance. The government office makes the final decision. This is an independent service.', 'नागरिकसाथी प्राथमिक मार्गदर्शन देते. अंतिम निर्णय शासकीय कार्यालय घेते. ही स्वतंत्र सेवा आहे.', 'नागरिकसाथी शुरुआती मार्गदर्शन देता है। अंतिम निर्णय सरकारी कार्यालय लेता है। यह एक स्वतंत्र सेवा है।'],
  connecting: ['Connecting to NagrikSaathi…', 'नागरिकसाथीशी जोडत आहे…', 'नागरिकसाथी से जुड़ रहे हैं…'],
  serviceDown: ['Could not connect to NagrikSaathi. Try again in a moment.', 'नागरिकसाथीशी संपर्क झाला नाही. थोड्या वेळाने पुन्हा प्रयत्न करा.', 'नागरिकसाथी से जुड़ नहीं पाए। थोड़ी देर में फिर कोशिश करें।'],
  serviceSetup: ['The assistant server is not configured.', 'सहाय्यकाची सेवा जोडलेली नाही.', 'सहायक का सर्वर सेट नहीं है।'],
  speechDown: ['Voice recording is unavailable. You can type your question.', 'आवाज नोंदवण्याची सेवा उपलब्ध नाही. प्रश्न लिहून पाठवता येईल.', 'आवाज़ रिकॉर्ड करने की सेवा उपलब्ध नहीं है। आप अपना सवाल लिख सकते हैं।'],
  speechUnavailable: ['Voice recording and spoken replies are unavailable. You can type your question.', 'आवाज नोंदवणे आणि उत्तर ऐकणे उपलब्ध नाही. प्रश्न लिहून पाठवता येईल.', 'आवाज़ रिकॉर्ड करना और जवाब सुनना उपलब्ध नहीं है। आप अपना सवाल लिख सकते हैं।'],
  speechChecking: ['Checking microphone availability…', 'मायक्रोफोन सेवा तपासत आहे…', 'माइक्रोफ़ोन सेवा की जाँच हो रही है…'],
  retryVoice: ['Retry voice service', 'आवाजाची सेवा पुन्हा तपासा', 'आवाज़ की सेवा फिर जाँचें'],
  transcriptionFallback: ['Try recording again, type your question, or choose a suggested action below.', 'पुन्हा ध्वनिमुद्रण करा, प्रश्न लिहा किंवा खाली सुचवलेला पर्याय निवडा.', 'फिर से रिकॉर्ड करें, अपना सवाल लिखें या नीचे सुझाया गया विकल्प चुनें।'],
  idle: ['Ready to listen', 'ऐकायला तयार', 'सुनने के लिए तैयार'],
  permission: ['Waiting for microphone permission…', 'मायक्रोफोनच्या परवानगीची प्रतीक्षा…', 'माइक्रोफ़ोन की अनुमति का इंतज़ार…'],
  recording: ['Listening…', 'ऐकत आहे…', 'सुन रहे हैं…'],
  transcribing: ['Turning your recording into text…', 'तुमचे बोलणे मजकुरात उतरवत आहे…', 'आपकी बात लिखी जा रही है…'],
  confirming: ['Check what we heard, then send.', 'मजकूर तपासा आणि मग पाठवा.', 'हमने जो सुना उसे जाँचकर भेजें।'],
  thinking: ['Preparing your answer…', 'उत्तर तयार करत आहे…', 'जवाब तैयार हो रहा है…'],
  synthesizing: ['Preparing spoken audio…', 'उत्तराचा आवाज तयार करत आहे…', 'जवाब की आवाज़ तैयार हो रही है…'],
  speaking: ['Playing the reply…', 'उत्तर ऐकवत आहे…', 'जवाब सुनाया जा रहा है…'],
  start: ['Start recording', 'बोलायला सुरुवात करा', 'रिकॉर्डिंग शुरू करें'],
  finish: ['Finish recording', 'बोलणे पूर्ण झाले', 'रिकॉर्डिंग पूरी करें'],
  cancelRecording: ['Cancel recording', 'ध्वनिमुद्रण रद्द करा', 'रिकॉर्डिंग रद्द करें'],
  timer: ['Elapsed recording time', 'ध्वनिमुद्रणाचा झालेला वेळ', 'रिकॉर्डिंग का बीता समय'],
  reply: ['NagrikSaathi', 'नागरिकसाथी', 'नागरिकसाथी'],
  you: ['You', 'तुम्ही', 'आप'],
  history: ['Conversation', 'संवाद', 'बातचीत'],
  privateMessage: ['Message withheld for privacy.', 'गोपनीयतेसाठी संदेश दाखवलेला नाही.', 'गोपनीयता के लिए संदेश छिपाया गया है।'],
  degraded: ['Using verified local scheme information while the AI service is limited.', 'एआय सेवा मर्यादित असल्याने योजनांची पडताळलेली स्थानिक माहिती वापरत आहोत.', 'एआई सेवा सीमित है। योजनाओं की जाँची हुई स्थानीय जानकारी इस्तेमाल हो रही है।'],
  play: ['Play reply', 'उत्तर ऐका', 'जवाब सुनें'],
  replay: ['Replay reply', 'उत्तर पुन्हा ऐका', 'जवाब फिर सुनें'],
  stop: ['Stop playback', 'आवाज थांबवा', 'आवाज़ रोकें'],
  typeInstead: ['Type a question', 'प्रश्न लिहा', 'सवाल लिखें'],
  typePlaceholder: ['Write your pension question…', 'पेन्शनबद्दल तुमचा प्रश्न लिहा…', 'पेंशन से जुड़ा सवाल लिखें…'],
  send: ['Send message', 'संदेश पाठवा', 'संदेश भेजें'],
  review: ['Review your transcript', 'तुमचे बोलणे मजकुरात तपासा', 'लिखी हुई बात जाँचें'],
  reviewNote: ['Correct any words, ages or amounts before sending.', 'पाठवण्यापूर्वी शब्द, वय आणि रक्कम तपासा.', 'भेजने से पहले शब्द, उम्र और रकम जाँच लें।'],
  detected: ['Language heard', 'ऐकू आलेली भाषा', 'सुनी गई भाषा'],
  confirm: ['Confirm and send', 'खात्री करून पाठवा', 'पुष्टि करके भेजें'],
  recordAgain: ['Record again', 'पुन्हा बोला', 'फिर से रिकॉर्ड करें'],
  cancel: ['Cancel', 'रद्द करा', 'रद्द करें'],
  suggestions: ['What would you like to do?', 'तुम्हाला काय करायचे आहे?', 'आप क्या करना चाहेंगे?'],
  find: ['Find pension schemes', 'पेन्शन योजना शोधा', 'पेंशन योजनाएँ खोजें'],
  findText: ['Which pension schemes are available in Maharashtra?', 'महाराष्ट्रात कोणत्या पेन्शन योजना आहेत?', 'महाराष्ट्र में कौन सी पेंशन योजनाएँ हैं?'],
  check: ['Check my eligibility', 'माझी पात्रता तपासा', 'मेरी पात्रता जाँचें'],
  checkText: ['Am I eligible for a pension scheme?', 'मी पेन्शन योजनेसाठी पात्र आहे का?', 'क्या मैं पेंशन योजना के लिए पात्र हूँ?'],
  docs: ['Required documents', 'आवश्यक कागदपत्रे', 'ज़रूरी दस्तावेज़'],
  docsText: ['Which documents do I need for a pension?', 'पेन्शनसाठी कोणती कागदपत्रे लागतात?', 'पेंशन के लिए कौन से दस्तावेज़ चाहिए?'],
  apply: ['How to apply', 'अर्ज कसा करायचा', 'आवेदन कैसे करें'],
  applyText: ['How do I apply for a pension?', 'पेन्शनसाठी अर्ज कसा करायचा?', 'पेंशन के लिए आवेदन कैसे करें?'],
  schemes: ['Pension schemes', 'पेन्शन योजना', 'पेंशन योजनाएँ'],
  evidenceEnglish: ['Detailed source information is provided in English.', 'स्रोतांमधील सविस्तर माहिती इंग्रजीत आहे.', 'स्रोतों की विस्तृत जानकारी अंग्रेज़ी में है।'],
  details: ['Scheme details', 'योजनेची सविस्तर माहिती', 'योजना की जानकारी'],
  criteria: ['Eligibility requirements', 'पात्रतेच्या अटी', 'पात्रता की शर्तें'],
  verification: ['Sources checked', 'स्रोत तपासल्याची तारीख', 'स्रोतों की जाँच की तारीख'],
  official: ['Official sources', 'अधिकृत स्रोत', 'आधिकारिक स्रोत'],
  officialLinks: ['Official application links', 'अर्जासाठी अधिकृत दुवे', 'आवेदन के आधिकारिक लिंक'],
  portalUnverified: ['Online submission has yet to be verified.', 'ऑनलाइन अर्ज सादर करता येतो का, याची पडताळणी बाकी आहे.', 'ऑनलाइन आवेदन जमा करने की पुष्टि बाकी है।'],
  benefits: ['Verified benefits', 'पडताळलेले लाभ', 'सत्यापित लाभ'],
  applySteps: ['Application steps', 'अर्ज करण्याच्या पायऱ्या', 'आवेदन के चरण'],
  notes: ['Important notes', 'महत्त्वाच्या सूचना', 'ज़रूरी जानकारी'],
  loadingDetails: ['Loading more scheme information…', 'योजनेची अधिक माहिती मिळवत आहे…', 'योजना की और जानकारी लोड हो रही है…'],
  detailsError: ['Could not load more scheme information.', 'योजनेची अधिक माहिती मिळाली नाही.', 'योजना की और जानकारी लोड नहीं हुई।'],
  retry: ['Try again', 'पुन्हा प्रयत्न करा', 'फिर कोशिश करें'],
  whyResult: ['Why this result?', 'हे उत्तर का मिळाले?', 'यह नतीजा क्यों मिला?'],
  verifyAtOffice: ['Check with the office', 'कार्यालयात खात्री करा', 'कार्यालय में पुष्टि करें'],
  unusedRoutes: ['Other conditions not needed here', 'या निकालासाठी आवश्यक नसलेल्या इतर अटी', 'इस नतीजे के लिए ज़रूरी नहीं अन्य शर्तें'],
  routeNote: ['These are alternative routes. You do not have to meet every option.', 'हे वेगवेगळे पर्याय आहेत. सर्व पर्यायांच्या अटी पूर्ण करणे आवश्यक नाही.', 'ये अलग-अलग विकल्प हैं। हर विकल्प की शर्तें पूरी करना ज़रूरी नहीं है।'],
  officialDecision: ['This is a preliminary check. Only the government office can approve a pension.', 'ही प्राथमिक तपासणी आहे. फक्त सरकारी कार्यालय पेन्शन मंजूर करू शकते.', 'यह शुरुआती जाँच है। केवल सरकारी कार्यालय पेंशन मंज़ूर कर सकता है।'],
  nextAction: ['Next step', 'पुढील पाऊल', 'अगला कदम'],
  nextDocuments: ['Ask for your document checklist or application steps.', 'कागदपत्रांची यादी किंवा अर्जाची पद्धत विचारा.', 'दस्तावेज़ों की सूची या आवेदन का तरीका पूछें।'],
  nextReview: ['Ask the Tehsildar to verify the conditions below.', 'खालील अटी तहसीलदारांकडून तपासून घ्या.', 'नीचे दी गई शर्तों की पुष्टि तहसीलदार से कराएँ।'],
  nextCorrect: ['Check the unmet conditions. Correct any answer or ask the receiving office to review it.', 'पूर्ण न झालेल्या अटी तपासा. उत्तर दुरुस्त करा किंवा कार्यालयात चौकशी करा.', 'अधूरी शर्तें जाँचें। जवाब सुधारें या कार्यालय में पूछें।'],
  nextState: ['This service covers Maharashtra. Check with the pension office in your state.', 'ही सेवा महाराष्ट्रासाठी आहे. आपल्या राज्यातील पेन्शन कार्यालयात विचारा.', 'यह सेवा महाराष्ट्र के लिए है। अपने राज्य के पेंशन कार्यालय में पूछें।'],
  nextFact: ['Please confirm', 'कृपया ही माहिती द्या', 'कृपया यह जानकारी दें'],
  ruleSources: ['Evidence and official links', 'पुरावे आणि अधिकृत दुवे', 'प्रमाण और आधिकारिक लिंक'],
  chooseCandidate: ['Check eligibility', 'पात्रता तपासा', 'पात्रता जाँचें'],
  applicantSummary: ['Confirmed applicant details', 'अर्जदाराची पुष्टी झालेली माहिती', 'आवेदक की पुष्टि की गई जानकारी'],
  assessment: ['Preliminary eligibility', 'प्राथमिक पात्रता', 'शुरुआती पात्रता'],
  missing: ['Information still needed', 'अजून हवी असलेली माहिती', 'अभी ज़रूरी जानकारी'],
  matched: ['Requirements met', 'पूर्ण झालेल्या अटी', 'पूरी हुई शर्तें'],
  unmet: ['Requirements unmet', 'पूर्ण न झालेल्या अटी', 'अधूरी शर्तें'],
  coordination: ['How benefits work together', 'लाभांचा एकत्रित विचार', 'योजनाओं के लाभ साथ कैसे मिलते हैं'],
  checklist: ['Your document checklist', 'तुमची कागदपत्रांची यादी', 'आपकी दस्तावेज़ सूची'],
  required: ['Official requirements', 'अधिकृतरीत्या आवश्यक', 'आधिकारिक रूप से ज़रूरी'],
  suggested: ['Suggested documents', 'सुचवलेली कागदपत्रे', 'सुझाए गए दस्तावेज़'],
  ready: ['Required documents ready', 'आवश्यक कागदपत्रे तयार', 'ज़रूरी दस्तावेज़ तैयार'],
  print: ['Print or save checklist', 'यादी छापा किंवा जतन करा', 'सूची प्रिंट या सेव करें'],
  back: ['Return to conversation', 'संवादाकडे परत जा', 'बातचीत पर लौटें'],
  expired: ['Your conversation ended after a period of inactivity. You can start a new conversation.', 'काही वेळ संवाद न झाल्यामुळे तो संपला. तुम्ही नवीन संवाद सुरू करू शकता.', 'कुछ समय तक बातचीत न होने से वह समाप्त हो गई। आप नई बातचीत शुरू कर सकते हैं।'],
  sessionLost: ['The previous conversation is no longer available. You can start a new conversation.', 'मागील संवाद आता उपलब्ध नाही. तुम्ही नवीन संवाद सुरू करू शकता.', 'पिछली बातचीत अब उपलब्ध नहीं है। आप नई बातचीत शुरू कर सकते हैं।'],
  denied: ['Microphone access was denied. Allow access in your browser or type your question.', 'मायक्रोफोनची परवानगी मिळाली नाही. ब्राउझरमध्ये परवानगी द्या किंवा प्रश्न लिहा.', 'माइक्रोफ़ोन की अनुमति नहीं मिली। ब्राउज़र में अनुमति दें या सवाल लिखें।'],
  unsupportedMic: ['This browser cannot record in a supported format. You can type your question.', 'या ब्राउझरमध्ये योग्य स्वरूपात ध्वनिमुद्रण करता येत नाही. तुम्ही प्रश्न लिहू शकता.', 'इस ब्राउज़र में समर्थित फ़ॉर्मैट में रिकॉर्डिंग नहीं हो सकती। आप सवाल लिख सकते हैं।'],
  microphoneError: ['Could not use the microphone. Check your device or type your question.', 'मायक्रोफोन वापरता आला नाही. उपकरण तपासा किंवा प्रश्न लिहा.', 'माइक्रोफ़ोन इस्तेमाल नहीं हो सका। अपना डिवाइस जाँचें या सवाल लिखें।'],
  unclear: ['We could not hear clear speech. Try again in a quieter place or type your question.', 'बोलणे स्पष्ट ऐकू आले नाही. शांत ठिकाणी पुन्हा बोला किंवा प्रश्न लिहा.', 'आवाज़ साफ़ नहीं सुनाई दी। शांत जगह पर फिर बोलें या सवाल लिखें।'],
  tooLong: ['The recording is too large or long. Try a shorter question.', 'ध्वनिमुद्रण खूप मोठे किंवा लांब आहे. छोटा प्रश्न विचारून पाहा.', 'रिकॉर्डिंग बहुत बड़ी या लंबी है। छोटा सवाल पूछकर देखें।'],
  privateAudio: ['The recording may contain private details. Try again without identifiers or credentials.', 'ध्वनिमुद्रणात खाजगी माहिती असू शकते. वैयक्तिक क्रमांक किंवा गोपनीय माहिती न सांगता पुन्हा बोला.', 'रिकॉर्डिंग में निजी जानकारी हो सकती है। निजी नंबर या गोपनीय जानकारी के बिना फिर बोलें।'],
  network: ['Check your internet connection and try again.', 'इंटरनेट जोडणी तपासा आणि पुन्हा प्रयत्न करा.', 'इंटरनेट कनेक्शन जाँचें और फिर कोशिश करें।'],
  speechError: ['The speech service could not complete the request. Try again or type your question.', 'आवाजाची सेवा विनंती पूर्ण करू शकली नाही. पुन्हा प्रयत्न करा किंवा प्रश्न लिहा.', 'आवाज़ की सेवा अनुरोध पूरा नहीं कर सकी। फिर कोशिश करें या सवाल लिखें।'],
  chatError: ['The conversation service is busy or unavailable. Try sending your question again.', 'संवाद सेवा व्यस्त आहे किंवा उपलब्ध नाही. प्रश्न पुन्हा पाठवा.', 'बातचीत की सेवा व्यस्त है या उपलब्ध नहीं है। अपना सवाल फिर भेजें।'],
  playbackError: ['Audio did not start. Tap play again to listen.', 'आवाज सुरू झाला नाही. ऐकण्यासाठी पुन्हा दाबा.', 'आवाज़ शुरू नहीं हुई। सुनने के लिए दोबारा प्ले दबाएँ।'],
  audioExpired: ['This spoken reply has expired. Ask your question again for a new reply.', 'हे ध्वनी उत्तर आता उपलब्ध नाही. नवीन उत्तरासाठी प्रश्न पुन्हा विचारा.', 'इस जवाब की आवाज़ अब उपलब्ध नहीं है। नए जवाब के लिए फिर पूछें।'],
} satisfies Record<string, Translation>

const statuses: Record<AssessmentStatus, Translation> = {
  potentially_eligible: ['May be eligible', 'पात्र ठरण्याची शक्यता', 'पात्र हो सकते हैं'],
  criteria_not_met: ['Criteria not met', 'अटी पूर्ण होत नाहीत', 'शर्तें पूरी नहीं हुईं'],
  insufficient_information: ['More information needed', 'अजून माहिती हवी', 'और जानकारी चाहिए'],
  requires_manual_verification: ['Office verification needed', 'कार्यालयीन पडताळणी आवश्यक', 'कार्यालय से पुष्टि ज़रूरी'],
  outside_supported_scope: ['Outside the scope of this service', 'या सेवेच्या कक्षेबाहेर', 'इस सेवा के दायरे से बाहर'],
}

const fields: Record<ApplicantField, Translation> = {
  state: ['State of residence', 'राहण्याचे राज्य', 'निवास का राज्य'],
  age: ['Age', 'वय', 'उम्र'],
  annual_income_inr: ['Annual household income', 'कुटुंबाचे वार्षिक उत्पन्न', 'परिवार की सालाना आय'],
  is_bpl: ['Below-poverty-line status', 'दारिद्र्यरेषेखालील (बीपीएल) स्थिती', 'गरीबी रेखा से नीचे (बीपीएल) की स्थिति'],
  beneficiary_category: ['Beneficiary category', 'लाभार्थी प्रवर्ग', 'लाभार्थी श्रेणी'],
  maharashtra_residency_years: ['Years living in Maharashtra', 'महाराष्ट्रातील वास्तव्याची वर्षे', 'महाराष्ट्र में रहने के वर्ष'],
  disability_percent: ['Disability percentage', 'दिव्यांगत्वाची टक्केवारी', 'दिव्यांगता का प्रतिशत'],
  has_other_monthly_government_benefit: ['Other monthly government benefit', 'इतर मासिक शासकीय लाभ', 'अन्य मासिक सरकारी लाभ'],
}

export type CopyKey = keyof typeof copy
export type Translate = (key: CopyKey) => string
const index = { en: 0, mr: 1, hi: 2 } as const

export function translator(language: Language): Translate {
  return (key) => copy[key][index[language]]
}

export function assessmentLabel(status: AssessmentStatus, language: Language) {
  return statuses[status][index[language]]
}

export function fieldLabel(field: ApplicantField, language: Language) {
  return fields[field][index[language]]
}
