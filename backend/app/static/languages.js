/* Local UI dictionaries: no report text or photos are sent to a translation service. */
(() => {
  const locales={en:'English',es:'Español',fr:'Français',hi:'हिन्दी',ur:'اردو',bn:'বাংলা',ta:'தமிழ்',te:'తెలుగు',ne:'नेपाली'};
  const codes=Object.keys(locales), dictionary={};
  const rows=`Language|Idioma|Langue|भाषा|زبان|ভাষা|மொழி|భాష|भाषा
Dashboard|Panel|Tableau de bord|डैशबोर्ड|ڈیش بورڈ|ড্যাশবোর্ড|முகப்பு|డాష్‌బోర్డ్|ड्यासबोर्ड
People & profiles|Personas y perfiles|Personnes et profils|लोग और प्रोफ़ाइल|لوگ اور پروفائلز|মানুষ ও প্রোফাইল|நபர்கள் மற்றும் சுயவிவரங்கள்|వ్యక్తులు మరియు ప్రొఫైల్‌లు|व्यक्ति र प्रोफाइलहरू
Person|Persona|Personne|व्यक्ति|فرد|ব্যক্তি|நபர்|వ్యక్తి|व्यक्ति
Past week|Última semana|Semaine passée|पिछला सप्ताह|گزشتہ ہفتہ|গত সপ্তাহ|கடந்த வாரம்|గత వారం|गत हप्ता
Past 30 days|Últimos 30 días|30 derniers jours|पिछले 30 दिन|گزشتہ 30 دن|গত ৩০ দিন|கடந்த 30 நாட்கள்|గత 30 రోజులు|पछिल्ला ३० दिन
All time|Todo el tiempo|Toute la période|पूरी अवधि|تمام وقت|সমস্ত সময়|எல்லா காலமும்|మొత్తం కాలం|सबै समय
Activity period|Período de actividad|Période d’activité|गतिविधि अवधि|سرگرمی کی مدت|কার্যক্রমের সময়কাল|செயல்பாட்டு காலம்|కార్యకలాప కాలం|गतिविधि अवधि
Full name|Nombre completo|Nom complet|पूरा नाम|پورا نام|পুরো নাম|முழு பெயர்|పూర్తి పేరు|पूरा नाम
Save profile|Guardar perfil|Enregistrer le profil|प्रोफ़ाइल सहेजें|پروفائل محفوظ کریں|প্রোফাইল সংরক্ষণ করুন|சுயவிவரத்தைச் சேமி|ప్రొఫైల్ సేవ్ చేయండి|प्रोफाइल सुरक्षित गर्नुहोस्
Profile saved.|Perfil guardado.|Profil enregistré.|प्रोफ़ाइल सहेजी गई।|پروفائل محفوظ ہوگئی۔|প্রোফাইল সংরক্ষিত হয়েছে।|சுயவிவரம் சேமிக்கப்பட்டது.|ప్రొఫైల్ సేవ్ అయింది.|प्रोफाइल सुरक्षित भयो।
Assigned projects|Proyectos asignados|Projets attribués|सौंपे गए प्रोजेक्ट|تفویض کردہ منصوبے|নির্ধারিত প্রকল্প|ஒதுக்கப்பட்ட திட்டங்கள்|కేటాయించిన ప్రాజెక్ట్‌లు|तोकिएका परियोजनाहरू
Reports & feedback|Informes y comentarios|Rapports et retours|रिपोर्ट और प्रतिक्रिया|رپورٹس اور رائے|প্রতিবেদন ও মতামত|அறிக்கைகள் மற்றும் கருத்துகள்|నివేదికలు మరియు అభిప్రాయం|प्रतिवेदन र प्रतिक्रिया
Reports submitted this week|Informes enviados esta semana|Rapports soumis cette semaine|इस सप्ताह जमा रिपोर्ट|اس ہفتے جمع شدہ رپورٹس|এই সপ্তাহে জমা দেওয়া প্রতিবেদন|இந்த வாரம் சமர்ப்பித்த அறிக்கைகள்|ఈ వారం సమర్పించిన నివేదికలు|यस हप्ता बुझाइएका प्रतिवेदन
Awaiting corrections|Pendientes de corrección|En attente de corrections|सुधार की प्रतीक्षा|اصلاحات کے منتظر|সংশোধনের অপেক্ষায়|திருத்தங்களுக்குக் காத்திருக்கிறது|సవరణల కోసం వేచి ఉంది|सुधारको प्रतीक्षामा
Last action by|Última acción por|Dernière action par|अंतिम कार्रवाईकर्ता|آخری کارروائی کرنے والا|সর্বশেষ কাজ করেছেন|கடைசியாகச் செயல்பட்டவர்|చివరి చర్య చేసినవారు|अन्तिम कार्य गर्ने
View report|Ver informe|Voir le rapport|रिपोर्ट देखें|رپورٹ دیکھیں|প্রতিবেদন দেখুন|அறிக்கையைப் பார்|నివేదిక చూడండి|प्रतिवेदन हेर्नुहोस्
No reports in this period.|No hay informes en este período.|Aucun rapport sur cette période.|इस अवधि में कोई रिपोर्ट नहीं।|اس مدت میں کوئی رپورٹ نہیں۔|এই সময়ে কোনো প্রতিবেদন নেই।|இந்தக் காலத்தில் அறிக்கைகள் இல்லை.|ఈ కాలంలో నివేదికలు లేవు.|यस अवधिमा प्रतिवेदन छैनन्।
Project manager|Responsable del proyecto|Responsable de projet|प्रोजेक्ट प्रबंधक|منصوبے کا مینیجر|প্রকল্প ব্যবস্থাপক|திட்ட மேலாளர்|ప్రాజెక్ట్ మేనేజర్|परियोजना प्रबन्धक
Farmer|Agricultor|Agriculteur|किसान|کسان|কৃষক|விவசாயி|రైతు|किसान
Administrator|Administrador|Administrateur|प्रशासक|منتظم|প্রশাসক|நிர்வாகி|నిర్వాహకుడు|प्रशासक
Log in|Iniciar sesión|Se connecter|लॉग इन|لاگ ان|লগ ইন|உள்நுழை|లాగిన్|लग इन
Log in to FieldMRV|Iniciar sesión en FieldMRV|Se connecter à FieldMRV|FieldMRV में लॉग इन|FieldMRV میں لاگ ان|FieldMRV-এ লগ ইন|FieldMRV இல் உள்நுழை|FieldMRV లో లాగిన్|FieldMRV मा लग इन
Enter your username and password.|Introduce tu usuario y contraseña.|Saisissez votre identifiant et mot de passe.|अपना उपयोगकर्ता नाम और पासवर्ड दर्ज करें।|اپنا صارف نام اور پاس ورڈ درج کریں۔|আপনার ব্যবহারকারীর নাম ও পাসওয়ার্ড লিখুন।|பயனர்பெயர் மற்றும் கடவுச்சொல்லை உள்ளிடவும்.|మీ వినియోగదారు పేరు మరియు పాస్‌వర్డ్ నమోదు చేయండి.|प्रयोगकर्ता नाम र पासवर्ड लेख्नुहोस्।
Username|Usuario|Identifiant|उपयोगकर्ता नाम|صارف نام|ব্যবহারকারীর নাম|பயனர்பெயர்|వినియోగదారు పేరు|प्रयोगकर्ता नाम
Password|Contraseña|Mot de passe|पासवर्ड|پاس ورڈ|পাসওয়ার্ড|கடவுச்சொல்|పాస్‌వర్డ్|पासवर्ड
Sign out|Cerrar sesión|Se déconnecter|लॉग आउट|لاگ آؤٹ|লগ আউট|வெளியேறு|లాగౌట్|लग आउट
Forgot your password?|¿Olvidaste tu contraseña?|Mot de passe oublié ?|पासवर्ड भूल गए?|پاس ورڈ بھول گئے؟|পাসওয়ার্ড ভুলে গেছেন?|கடவுச்சொல் மறந்துவிட்டதா?|పాస్‌వర్డ్ మర్చిపోయారా?|पासवर्ड बिर्सनुभयो?
Project|Proyecto|Projet|प्रोजेक्ट|منصوبہ|প্রকল্প|திட்டம்|ప్రాజెక్ట్|परियोजना
Site|Sitio|Site|स्थल|مقام|স্থান|தளம்|స్థలం|स्थल
Status|Estado|Statut|स्थिति|حیثیت|অবস্থা|நிலை|స్థితి|स्थिति
All sites|Todos los sitios|Tous les sites|सभी स्थल|تمام مقامات|সব স্থান|அனைத்து தளங்கள்|అన్ని స్థలాలు|सबै स्थल
All statuses|Todos los estados|Tous les statuts|सभी स्थितियाँ|تمام حیثیتیں|সব অবস্থা|அனைத்து நிலைகள்|అన్ని స్థితులు|सबै स्थिति
Choose a project|Elegir proyecto|Choisir un projet|प्रोजेक्ट चुनें|منصوبہ منتخب کریں|প্রকল্প বেছে নিন|திட்டத்தைத் தேர்ந்தெடு|ప్రాజెక్ట్ ఎంచుకోండి|परियोजना छान्नुहोस्
Choose a site|Elegir sitio|Choisir un site|स्थल चुनें|مقام منتخب کریں|স্থান বেছে নিন|தளத்தைத் தேர்ந்தெடு|స్థలం ఎంచుకోండి|स्थल छान्नुहोस्
In review|En revisión|En cours d’examen|समीक्षाधीन|زیر جائزہ|পর্যালোচনাধীন|மதிப்பாய்வில்|సమీక్షలో|समीक्षामा
Flagged|Señalado|Signalé|चिह्नित|نشان زد|চিহ্নিত|குறிக்கப்பட்டது|గుర్తించబడింది|चिन्ह लगाइएको
In review (flagged)|En revisión (señalado)|En examen (signalé)|समीक्षाधीन (चिह्नित)|زیر جائزہ (نشان زد)|পর্যালোচনাধীন (চিহ্নিত)|மதிப்பாய்வில் (குறிக்கப்பட்டது)|సమీక్షలో (గుర్తించబడింది)|समीक्षामा (चिन्हित)
Accepted|Aceptado|Accepté|स्वीकृत|منظور شدہ|গৃহীত|ஏற்கப்பட்டது|ఆమోదించబడింది|स्वीकृत
Rejected|Rechazado|Rejeté|अस्वीकृत|مسترد|প্রত্যাখ্যাত|நிராகரிக்கப்பட்டது|తిరస్కరించబడింది|अस्वीकृत
Rejected / corrections requested|Rechazado / corregir|Rejeté / corrections demandées|अस्वीकृत / सुधार माँगा गया|مسترد / اصلاحات مطلوب|প্রত্যাখ্যাত / সংশোধন চাওয়া হয়েছে|நிராகரிப்பு / திருத்தம் தேவை|తిరస్కరణ / సవరణలు అవసరం|अस्वीकृत / सुधार अनुरोध
Unassigned|Sin asignar|Non attribué|असाइन नहीं|غیر تفویض شدہ|অনির্ধারিত|ஒதுக்கப்படவில்லை|కేటాయించబడలేదు|नतोकिएको
Review notes|Notas de revisión|Notes de révision|समीक्षा टिप्पणियाँ|جائزے کے نوٹس|পর্যালোচনার মন্তব্য|மதிப்பாய்வுக் குறிப்புகள்|సమీక్ష గమనికలు|समीक्षा टिप्पणी
No review notes|Sin notas de revisión|Aucune note|कोई समीक्षा टिप्पणी नहीं|جائزے کے نوٹس نہیں|পর্যালোচনার মন্তব্য নেই|மதிப்பாய்வுக் குறிப்புகள் இல்லை|సమీక్ష గమనికలు లేవు|समीक्षा टिप्पणी छैन
Review delegate|Revisor asignado|Responsable de révision|समीक्षा प्रतिनिधि|جائزے کا نمائندہ|পর্যালোচনার প্রতিনিধি|மதிப்பாய்வுப் பொறுப்பாளர்|సమీక్ష ప్రతినిధి|समीक्षा प्रतिनिधि
Review updates|Actualizaciones de revisión|Mises à jour de révision|समीक्षा अपडेट|جائزے کی تازہ معلومات|পর্যালোচনার আপডেট|மதிப்பாய்வு புதுப்பிப்புகள்|సమీక్ష నవీకరణలు|समीक्षा अद्यावधिक
Refresh|Actualizar|Actualiser|रीफ़्रेश|تازہ کریں|রিফ্রেশ|புதுப்பி|రిఫ్రెష్|ताजा गर्नुहोस्
Refresh records|Actualizar registros|Actualiser les rapports|रिकॉर्ड रीफ़्रेश करें|ریکارڈ تازہ کریں|রেকর্ড রিফ্রেশ করুন|பதிவுகளைப் புதுப்பி|రికార్డులను రిఫ్రెష్ చేయండి|रेकर्ड ताजा गर्नुहोस्
View|Ver|Voir|देखें|دیکھیں|দেখুন|பார்|చూడండి|हेर्नुहोस्
Details|Detalles|Détails|विवरण|تفصیلات|বিস্তারিত|விவரங்கள்|వివరాలు|विवरण
Submitted by|Enviado por|Soumis par|जमा करने वाला|جمع کرانے والا|জমা দিয়েছেন|சமர்ப்பித்தவர்|సమర్పించినవారు|बुझाउने व्यक्ति
Submitted activities|Actividades enviadas|Activités soumises|जमा गतिविधियाँ|جمع شدہ سرگرمیاں|জমা দেওয়া কার্যক্রম|சமர்ப்பித்த செயல்பாடுகள்|సమర్పించిన కార్యకలాపాలు|बुझाइएका गतिविधिहरू
Activity date|Fecha de actividad|Date d’activité|गतिविधि तिथि|سرگرمی کی تاریخ|কার্যক্রমের তারিখ|செயல்பாட்டு தேதி|కార్యకలాప తేదీ|गतिविधि मिति
Quantity|Cantidad|Quantité|मात्रा|مقدار|পরিমাণ|அளவு|పరిమాణం|परिमाण
My past reports|Mis informes anteriores|Mes rapports précédents|मेरी पिछली रिपोर्ट|میری سابقہ رپورٹس|আমার আগের প্রতিবেদন|எனது முந்தைய அறிக்கைகள்|నా గత నివేదికలు|मेरा अघिल्ला प्रतिवेदन
View my past reports|Ver mis informes anteriores|Voir mes rapports précédents|मेरी पिछली रिपोर्ट देखें|میری سابقہ رپورٹس دیکھیں|আমার আগের প্রতিবেদন দেখুন|எனது முந்தைய அறிக்கைகளைப் பார்|నా గత నివేదికలు చూడండి|मेरा अघिल्ला प्रतिवेदन हेर्नुहोस्
Record activity|Registrar actividad|Enregistrer une activité|गतिविधि दर्ज करें|سرگرمی درج کریں|কার্যক্রম লিখুন|செயல்பாட்டைப் பதிவு செய்|కార్యకలాపం నమోదు చేయండి|गतिविधि लेख्नुहोस्
Record your work.|Registra tu trabajo.|Enregistrez votre travail.|अपना काम दर्ज करें।|اپنا کام درج کریں۔|আপনার কাজ লিখুন।|உங்கள் வேலையைப் பதிவு செய்யுங்கள்.|మీ పనిని నమోదు చేయండి.|आफ्नो काम लेख्नुहोस्।
Where & when|Dónde y cuándo|Où et quand|कहाँ और कब|کہاں اور کب|কোথায় ও কখন|எங்கே மற்றும் எப்போது|ఎక్కడ మరియు ఎప్పుడు|कहाँ र कहिले
Batch details|Detalles del lote|Détails du lot|बैच विवरण|بیچ کی تفصیلات|ব্যাচের বিবরণ|தொகுதி விவரங்கள்|బ్యాచ్ వివరాలు|ब्याच विवरण
Batch / record reference|Referencia del lote|Référence du lot|बैच / रिकॉर्ड संदर्भ|بیچ / ریکارڈ حوالہ|ব্যাচ / রেকর্ডের রেফারেন্স|தொகுதி / பதிவு குறிப்பு|బ్యాచ్ / రికార్డ్ సూచన|ब्याच / रेकर्ड सन्दर्भ
Field notes|Notas de campo|Notes de terrain|फ़ील्ड टिप्पणियाँ|فیلڈ نوٹس|মাঠের মন্তব্য|களக் குறிப்புகள்|క్షేత్ర గమనికలు|स्थलगत टिप्पणी
Photo evidence|Evidencia fotográfica|Preuves photographiques|फ़ोटो साक्ष्य|تصویری ثبوت|ছবির প্রমাণ|புகைப்பட ஆதாரம்|ఫోటో ఆధారం|फोटो प्रमाण
Add photos|Añadir fotos|Ajouter des photos|फ़ोटो जोड़ें|تصاویر شامل کریں|ছবি যোগ করুন|புகைப்படங்களைச் சேர்|ఫోటోలు జోడించండి|फोटो थप्नुहोस्
Take a photo|Tomar foto|Prendre une photo|फ़ोटो लें|تصویر لیں|ছবি তুলুন|புகைப்படம் எடு|ఫోటో తీయండి|फोटो खिच्नुहोस्
Save draft|Guardar borrador|Enregistrer le brouillon|ड्राफ्ट सहेजें|مسودہ محفوظ کریں|খসড়া সংরক্ষণ করুন|வரைவைச் சேமி|డ్రాఫ్ట్ సేవ్ చేయండి|मस्यौदा सुरक्षित गर्नुहोस्
Submit activity →|Enviar actividad →|Soumettre l’activité →|गतिविधि जमा करें →|سرگرمی جمع کریں ←|কার্যক্রম জমা দিন →|செயல்பாட்டைச் சமர்ப்பி →|కార్యకలాపం సమర్పించండి →|गतिविधि बुझाउनुहोस् →
Save to queue & start next report|Guardar en cola y empezar otro|Mettre en attente et commencer un autre|कतार में सहेजें और अगली रिपोर्ट शुरू करें|قطار میں محفوظ کریں اور اگلی رپورٹ شروع کریں|সারিতে রাখুন ও পরের প্রতিবেদন শুরু করুন|வரிசையில் சேமித்து அடுத்த அறிக்கையைத் தொடங்கு|క్యూలో సేవ్ చేసి తదుపరి నివేదిక ప్రారంభించండి|लाममा राखी अर्को प्रतिवेदन सुरु गर्नुहोस्
Reports waiting to sync|Informes pendientes de sincronizar|Rapports en attente de synchronisation|सिंक की प्रतीक्षा में रिपोर्ट|ہم آہنگی کے منتظر رپورٹس|সিঙ্কের অপেক্ষায় প্রতিবেদন|ஒத்திசைக்கக் காத்திருக்கும் அறிக்கைகள்|సింక్ కోసం వేచి ఉన్న నివేదికలు|सिङ्क हुन बाँकी प्रतिवेदन
Sync queued reports|Sincronizar informes en cola|Synchroniser les rapports en attente|कतार की रिपोर्ट सिंक करें|قطار کی رپورٹس ہم آہنگ کریں|সারির প্রতিবেদন সিঙ্ক করুন|வரிசை அறிக்கைகளை ஒத்திசை|క్యూలోని నివేదికలను సింక్ చేయండి|लामका प्रतिवेदन सिङ्क गर्नुहोस्
Optional file backup|Copia de seguridad opcional|Sauvegarde facultative|वैकल्पिक फ़ाइल बैकअप|اختیاری فائل بیک اپ|ঐচ্ছিক ফাইল ব্যাকআপ|விருப்பக் கோப்பு காப்பு|ఐచ్ఛిక ఫైల్ బ్యాకప్|वैकल्पिक फाइल ब्याकअप
Export backup|Exportar copia|Exporter une sauvegarde|बैकअप निर्यात करें|بیک اپ برآمد کریں|ব্যাকআপ রপ্তানি করুন|காப்பை ஏற்றுமதி செய்|బ్యాకప్ ఎగుమతి చేయండి|ब्याकअप निर्यात गर्नुहोस्
Clear saved draft|Borrar borrador guardado|Effacer le brouillon enregistré|सहेजा ड्राफ्ट मिटाएँ|محفوظ مسودہ صاف کریں|সংরক্ষিত খসড়া মুছুন|சேமித்த வரைவை நீக்கு|సేవ్ చేసిన డ్రాఫ్ట్ తొలగించండి|सुरक्षित मस्यौदा हटाउनुहोस्
Close|Cerrar|Fermer|बंद करें|بند کریں|বন্ধ করুন|மூடு|మూసివేయండి|बन्द गर्नुहोस्
Remove|Quitar|Supprimer|हटाएँ|ہٹائیں|সরান|நீக்கு|తొలగించండి|हटाउनुहोस्
Required|Obligatorio|Obligatoire|आवश्यक|ضروری|প্রয়োজনীয়|கட்டாயம்|అవసరం|आवश्यक
Optional|Opcional|Facultatif|वैकल्पिक|اختیاری|ঐচ্ছিক|விருப்பம்|ఐచ్ఛికం|वैकल्पिक
Production date|Fecha de producción|Date de production|उत्पादन तिथि|پیداوار کی تاریخ|উৎপাদনের তারিখ|உற்பத்தி தேதி|ఉత్పత్తి తేదీ|उत्पादन मिति
Feedstock|Materia prima|Matière première|कच्चा माल|خام مال|কাঁচামাল|மூலப்பொருள்|ముడి పదార్థం|कच्चा पदार्थ
Production method|Método de producción|Méthode de production|उत्पादन विधि|پیداوار کا طریقہ|উৎপাদন পদ্ধতি|உற்பத்தி முறை|ఉత్పత్తి పద్ధతి|उत्पादन विधि
Biochar produced (kg)|Biocarbón producido (kg)|Biochar produit (kg)|उत्पादित बायोचार (kg)|تیار بائیوچار (kg)|উৎপাদিত বায়োচার (kg)|உற்பத்தியான பயோசார் (kg)|ఉత్పత్తి చేసిన బయోచార్ (kg)|उत्पादित बायोचार (kg)
Planting date|Fecha de plantación|Date de plantation|रोपण तिथि|پودے لگانے کی تاریخ|রোপণের তারিখ|நடவு தேதி|నాటిన తేదీ|रोपण मिति
Tree species|Especie de árbol|Espèce d’arbre|पेड़ की प्रजाति|درخت کی قسم|গাছের প্রজাতি|மர இனம்|చెట్టు జాతి|रूखको प्रजाति
Trees planted|Árboles plantados|Arbres plantés|लगाए गए पेड़|لگائے گئے درخت|রোপিত গাছ|நடப்பட்ட மரங்கள்|నాటిన చెట్లు|रोपिएका रूख
Area planted (ha)|Área plantada (ha)|Surface plantée (ha)|रोपित क्षेत्र (ha)|پودے لگانے کا رقبہ (ha)|রোপিত এলাকা (ha)|நடவு பரப்பு (ha)|నాటిన విస్తీర్ణం (ha)|रोपिएको क्षेत्र (ha)
Management practice|Práctica de manejo|Pratique de gestion|प्रबंधन अभ्यास|انتظامی طریقہ|ব্যবস্থাপনা পদ্ধতি|மேலாண்மை முறை|నిర్వహణ పద్ధతి|व्यवस्थापन अभ्यास
Area treated (ha)|Área tratada (ha)|Surface traitée (ha)|उपचारित क्षेत्र (ha)|زیر عمل رقبہ (ha)|পরিচর্যা করা এলাকা (ha)|சிகிச்சையளித்த பரப்பு (ha)|చికిత్స చేసిన విస్తీర్ణం (ha)|उपचार गरिएको क्षेत्र (ha)
Soil sample reference|Referencia de muestra de suelo|Référence de l’échantillon de sol|मिट्टी नमूना संदर्भ|مٹی کے نمونے کا حوالہ|মাটির নমুনার রেফারেন্স|மண் மாதிரி குறிப்பு|నేల నమూనా సూచన|माटो नमुना सन्दर्भ
Sample depth (cm)|Profundidad de muestra (cm)|Profondeur du prélèvement (cm)|नमूना गहराई (cm)|نمونے کی گہرائی (cm)|নমুনার গভীরতা (cm)|மாதிரி ஆழம் (cm)|నమూనా లోతు (cm)|नमुनाको गहिराइ (cm)
Installation date|Fecha de instalación|Date d’installation|स्थापना तिथि|تنصیب کی تاریخ|স্থাপনের তারিখ|நிறுவிய தேதி|స్థాపన తేదీ|जडान मिति
Stove model|Modelo de estufa|Modèle de cuisinière|चूल्हे का मॉडल|چولہے کا ماڈل|চুলার মডেল|அடுப்பு மாதிரி|పొయ్యి మోడల్|चुलो मोडेल
Stoves installed|Estufas instaladas|Cuisinières installées|स्थापित चूल्हे|نصب شدہ چولہے|স্থাপিত চুলা|நிறுவப்பட்ட அடுப்புகள்|స్థాపించిన పొయ్యిలు|जडान गरिएका चुलो
Household reference|Referencia del hogar|Référence du foyer|परिवार संदर्भ|گھرانے کا حوالہ|পরিবারের রেফারেন্স|குடும்பக் குறிப்பு|కుటుంబ సూచన|घरपरिवार सन्दर्भ
Serial / inventory reference|Referencia de serie / inventario|Référence série / inventaire|सीरियल / सूची संदर्भ|سیریل / انوینٹری حوالہ|সিরিয়াল / তালিকার রেফারেন্স|வரிசை / இருப்புக் குறிப்பு|సీరియల్ / జాబితా సూచన|क्रम / मौज्दात सन्दर्भ
Save review|Guardar revisión|Enregistrer la révision|समीक्षा सहेजें|جائزہ محفوظ کریں|পর্যালোচনা সংরক্ষণ করুন|மதிப்பாய்வைச் சேமி|సమీక్ష సేవ్ చేయండి|समीक्षा सुरक्षित गर्नुहोस्
Decision|Decisión|Décision|निर्णय|فیصلہ|সিদ্ধান্ত|முடிவு|నిర్ణయం|निर्णय
Issue flags|Alertas de problemas|Signalements|समस्या चिह्न|مسائل کے نشانات|সমস্যার চিহ্ন|சிக்கல் குறிகள்|సమస్య గుర్తులు|समस्या चिन्ह
Add issue flag|Añadir alerta|Ajouter un signalement|समस्या चिह्न जोड़ें|مسئلے کا نشان شامل کریں|সমস্যার চিহ্ন যোগ করুন|சிக்கல் குறியைச் சேர்|సమస్య గుర్తు జోడించండి|समस्या चिन्ह थप्नुहोस्
Download CSV|Descargar CSV|Télécharger CSV|CSV डाउनलोड करें|CSV ڈاؤن لوڈ کریں|CSV ডাউনলোড করুন|CSV பதிவிறக்கு|CSV డౌన్‌లోడ్ చేయండి|CSV डाउनलोड गर्नुहोस्
Download PDF|Descargar PDF|Télécharger PDF|PDF डाउनलोड करें|PDF ڈاؤن لوڈ کریں|PDF ডাউনলোড করুন|PDF பதிவிறக்கு|PDF డౌన్‌లోడ్ చేయండి|PDF डाउनलोड गर्नुहोस्
Project settings|Configuración del proyecto|Paramètres du projet|प्रोजेक्ट सेटिंग|منصوبے کی ترتیبات|প্রকল্পের সেটিংস|திட்ட அமைப்புகள்|ప్రాజెక్ట్ సెట్టింగ్‌లు|परियोजना सेटिङ
AI review criteria|Criterios de revisión IA|Critères de révision IA|AI समीक्षा मानदंड|AI جائزے کے معیار|AI পর্যালোচনার মানদণ্ড|AI மதிப்பாய்வு அளவுகோல்கள்|AI సమీక్ష ప్రమాణాలు|AI समीक्षा मापदण्ड
Run AI review|Ejecutar revisión IA|Lancer la révision IA|AI समीक्षा चलाएँ|AI جائزہ چلائیں|AI পর্যালোচনা চালান|AI மதிப்பாய்வை இயக்கு|AI సమీక్ష అమలు చేయండి|AI समीक्षा चलाउनुहोस्`;
  const extraRows=`PROJECT OVERVIEW|RESUMEN DEL PROYECTO|APERÇU DU PROJET|प्रोजेक्ट अवलोकन|منصوبے کا جائزہ|প্রকল্পের সারসংক্ষেপ|திட்டக் கண்ணோட்டம்|ప్రాజెక్ట్ అవలోకనం|परियोजनाको अवलोकन
Check submitted activities, see who recorded them, and inspect their details.|Revisa las actividades enviadas, quién las registró y sus detalles.|Consultez les activités soumises, leurs auteurs et leurs détails.|जमा की गई गतिविधियाँ, उन्हें दर्ज करने वाले लोग और उनका विवरण देखें।|جمع شدہ سرگرمیاں، انہیں درج کرنے والے افراد اور ان کی تفصیلات دیکھیں۔|জমা দেওয়া কার্যক্রম, কে লিখেছেন এবং বিস্তারিত দেখুন।|சமர்ப்பித்த செயல்பாடுகள், பதிவு செய்தவர்கள் மற்றும் விவரங்களைப் பார்க்கவும்.|సమర్పించిన కార్యకలాపాలు, వాటిని నమోదు చేసినవారు మరియు వివరాలు చూడండి.|बुझाइएका गतिविधि, तिनलाई लेख्ने व्यक्ति र विवरण हेर्नुहोस्।
RECORDS IN THIS VIEW|REGISTROS EN ESTA VISTA|RAPPORTS DANS CETTE VUE|इस दृश्य में रिकॉर्ड|اس منظر میں ریکارڈ|এই দৃশ্যের রেকর্ড|இந்தக் காட்சியில் பதிவுகள்|ఈ వీక్షణలో రికార్డులు|यस दृश्यका रेकर्ड
TOTAL RECORDED|TOTAL REGISTRADO|TOTAL ENREGISTRÉ|कुल दर्ज मात्रा|کل درج شدہ مقدار|মোট নথিভুক্ত পরিমাণ|மொத்தம் பதிவு செய்த அளவு|మొత్తం నమోదు చేసిన పరిమాణం|कुल लेखिएको परिमाण
Material / practice|Material / práctica|Matière / pratique|सामग्री / अभ्यास|مواد / طریقہ|উপকরণ / পদ্ধতি|பொருள் / நடைமுறை|పదార్థం / పద్ధతి|सामग्री / अभ्यास
Manager|Responsable|Responsable|प्रबंधक|مینیجر|ব্যবস্থাপক|மேலாளர்|మేనేజర్|प्रबन्धक
Loading your projects…|Cargando tus proyectos…|Chargement de vos projets…|आपके प्रोजेक्ट लोड हो रहे हैं…|آپ کے منصوبے لوڈ ہو رہے ہیں…|আপনার প্রকল্প লোড হচ্ছে…|உங்கள் திட்டங்கள் ஏற்றப்படுகின்றன…|మీ ప్రాజెక్ట్‌లు లోడ్ అవుతున్నాయి…|तपाईंका परियोजना लोड हुँदैछन्…
Activity details|Detalles de la actividad|Détails de l’activité|गतिविधि विवरण|سرگرمی کی تفصیلات|কার্যক্রমের বিবরণ|செயல்பாட்டு விவரங்கள்|కార్యకలాప వివరాలు|गतिविधिको विवरण
Review report|Revisar informe|Examiner le rapport|रिपोर्ट की समीक्षा करें|رپورٹ کا جائزہ لیں|প্রতিবেদন পর্যালোচনা করুন|அறிக்கையை மதிப்பாய்வு செய்|నివేదిక సమీక్షించండి|प्रतिवेदन समीक्षा गर्नुहोस्
In review — flagged|En revisión — señalado|En examen — signalé|समीक्षाधीन — चिह्नित|زیر جائزہ — نشان زد|পর্যালোচনাধীন — চিহ্নিত|மதிப்பாய்வில் — குறிக்கப்பட்டது|సమీక్షలో — గుర్తించబడింది|समीक्षामा — चिन्हित
Use account draft|Usar borrador de la cuenta|Utiliser le brouillon du compte|खाते का ड्राफ्ट लें|اکاؤنٹ کا مسودہ استعمال کریں|অ্যাকাউন্টের খসড়া ব্যবহার করুন|கணக்கு வரைவைப் பயன்படுத்து|ఖాతా డ్రాఫ్ట్ ఉపయోగించండి|खाताको मस्यौदा लिनुहोस्
Keep this device's draft|Conservar borrador local|Garder le brouillon de cet appareil|इस डिवाइस का ड्राफ्ट रखें|اس آلے کا مسودہ رکھیں|এই ডিভাইসের খসড়া রাখুন|இந்தச் சாதனத்தின் வரைவை வைத்திரு|ఈ పరికరం డ్రాఫ్ట్ ఉంచండి|यस उपकरणको मस्यौदा राख्नुहोस्
Restore exported backup|Restaurar copia exportada|Restaurer une sauvegarde exportée|निर्यात बैकअप बहाल करें|برآمد شدہ بیک اپ بحال کریں|রপ্তানি করা ব্যাকআপ ফেরত আনুন|காப்பை மீட்டமை|బ్యాకప్ పునరుద్ధరించండి|ब्याकअप फर्काउनुहोस्
Offline access uses this browser and device.|El acceso sin conexión usa este navegador y dispositivo.|L’accès hors ligne utilise ce navigateur et cet appareil.|ऑफ़लाइन पहुँच इसी ब्राउज़र और डिवाइस पर है।|آف لائن رسائی اسی براؤزر اور آلے پر ہے۔|অফলাইন কাজ এই ব্রাউজার ও ডিভাইসে চলে।|இணையமற்ற அணுகல் இந்த உலாவி மற்றும் சாதனத்தில் உள்ளது.|ఆఫ్‌లైన్ ప్రాప్యత ఈ బ్రౌజర్ మరియు పరికరంలో ఉంది.|अफलाइन पहुँच यही ब्राउजर र उपकरणमा हुन्छ।
Keep a backup before clearing browser storage.|Guarda una copia antes de borrar el almacenamiento.|Gardez une sauvegarde avant d’effacer le stockage.|ब्राउज़र स्टोरेज मिटाने से पहले बैकअप लें।|براؤزر ذخیرہ صاف کرنے سے پہلے بیک اپ لیں۔|ব্রাউজার স্টোরেজ মোছার আগে ব্যাকআপ নিন।|உலாவிச் சேமிப்பை அழிக்கும் முன் காப்பு எடுக்கவும்.|బ్రౌజర్ నిల్వ తొలగించే ముందు బ్యాకప్ తీసుకోండి.|ब्राउजर भण्डारण मेट्नुअघि ब्याकअप लिनुहोस्।
Clearing browser storage can remove unsent reports.|Borrar el almacenamiento puede eliminar informes sin enviar.|Effacer le stockage peut supprimer les rapports non envoyés.|ब्राउज़र स्टोरेज मिटाने से न भेजी रिपोर्ट मिट सकती हैं।|براؤزر ذخیرہ صاف کرنے سے غیر ارسال شدہ رپورٹس مٹ سکتی ہیں۔|ব্রাউজার স্টোরেজ মুছলে না পাঠানো প্রতিবেদন মুছে যেতে পারে।|உலாவிச் சேமிப்பை அழித்தால் அனுப்பாத அறிக்கைகள் நீங்கலாம்.|బ్రౌజర్ నిల్వ తొలగిస్తే పంపని నివేదికలు పోవచ్చు.|ब्राउजर भण्डारण मेट्दा नपठाइएका प्रतिवेदन मेटिन सक्छन्।
Profiles and reviews require internet.|Los perfiles y revisiones requieren internet.|Les profils et révisions nécessitent internet.|प्रोफ़ाइल और समीक्षा के लिए इंटरनेट चाहिए।|پروفائل اور جائزے کے لیے انٹرنیٹ درکار ہے۔|প্রোফাইল ও পর্যালোচনায় ইন্টারনেট লাগে।|சுயவிவரங்களுக்கும் மதிப்பாய்வுக்கும் இணையம் தேவை.|ప్రొఫైల్‌లు మరియు సమీక్షలకు ఇంటర్నెట్ అవసరం.|प्रोफाइल र समीक्षालाई इन्टरनेट चाहिन्छ।
New password|Nueva contraseña|Nouveau mot de passe|नया पासवर्ड|نیا پاس ورڈ|নতুন পাসওয়ার্ড|புதிய கடவுச்சொல்|కొత్త పాస్‌వర్డ్|नयाँ पासवर्ड
Confirm password|Confirmar contraseña|Confirmer le mot de passe|पासवर्ड की पुष्टि करें|پاس ورڈ کی تصدیق کریں|পাসওয়ার্ড নিশ্চিত করুন|கடவுச்சொல்லை உறுதிப்படுத்து|పాస్‌వర్డ్ నిర్ధారించండి|पासवर्ड पुष्टि गर्नुहोस्
Save new password|Guardar nueva contraseña|Enregistrer le nouveau mot de passe|नया पासवर्ड सहेजें|نیا پاس ورڈ محفوظ کریں|নতুন পাসওয়ার্ড সংরক্ষণ করুন|புதிய கடவுச்சொல்லைச் சேமி|కొత్త పాస్‌వర్డ్ సేవ్ చేయండి|नयाँ पासवर्ड सुरक्षित गर्नुहोस्
Account email|Correo de la cuenta|Adresse e-mail du compte|खाते का ईमेल|اکاؤنٹ ای میل|অ্যাকাউন্টের ইমেইল|கணக்கு மின்னஞ்சல்|ఖాతా ఇమెయిల్|खाताको इमेल
Send reset link|Enviar enlace de restablecimiento|Envoyer le lien de réinitialisation|रीसेट लिंक भेजें|ری سیٹ لنک بھیجیں|রিসেট লিংক পাঠান|மீட்டமைப்பு இணைப்பை அனுப்பு|రీసెట్ లింక్ పంపండి|रिसेट लिङ्क पठाउनुहोस्
Back to login|Volver al inicio de sesión|Retour à la connexion|लॉग इन पर वापस जाएँ|لاگ ان پر واپس جائیں|লগইনে ফিরুন|உள்நுழைவுக்குத் திரும்பு|లాగిన్‌కు తిరిగి వెళ్ళండి|लग इनमा फर्कनुहोस्
Sign in|Iniciar sesión|Se connecter|लॉग इन करें|لاگ ان کریں|লগ ইন করুন|உள்நுழை|లాగిన్ చేయండి|लग इन गर्नुहोस्
Email|Correo electrónico|E-mail|ईमेल|ای میل|ইমেইল|மின்னஞ்சல்|ఇమెయిల్|इमेल
Name|Nombre|Nom|नाम|نام|নাম|பெயர்|పేరు|नाम
Returned by|Devuelto por|Renvoyé par|वापस भेजने वाला|واپس بھیجنے والا|ফেরত দিয়েছেন|திருப்பி அனுப்பியவர்|తిరిగి పంపినవారు|फिर्ता पठाउने व्यक्ति
Ready for offline collection|Listo para trabajar sin conexión|Prêt pour la collecte hors ligne|ऑफ़लाइन संग्रह के लिए तैयार|آف لائن کام کے لیے تیار|অফলাইনে কাজের জন্য প্রস্তুত|இணையமின்றி சேகரிக்கத் தயார்|ఆఫ్‌లైన్ సేకరణకు సిద్ధం|अफलाइन सङ्कलनका लागि तयार
Offline setup incomplete|Configuración sin conexión incompleta|Configuration hors ligne incomplète|ऑफ़लाइन तैयारी अधूरी|آف لائن تیاری نامکمل|অফলাইন প্রস্তুতি অসম্পূর্ণ|இணையமற்ற அமைப்பு முழுமையடையவில்லை|ఆఫ్‌లైన్ ఏర్పాటు అసంపూర్తి|अफलाइन तयारी अपूरो
Checking offline access…|Comprobando acceso sin conexión…|Vérification de l’accès hors ligne…|ऑफ़लाइन पहुँच जाँची जा रही है…|آف لائن رسائی کی جانچ…|অফলাইন প্রবেশ যাচাই হচ্ছে…|இணையமற்ற அணுகல் சரிபார்க்கப்படுகிறது…|ఆఫ్‌లైన్ ప్రాప్యత తనిఖీ జరుగుతోంది…|अफलाइन पहुँच जाँच हुँदैछ…
Check again|Comprobar de nuevo|Vérifier à nouveau|फिर जाँचें|دوبارہ جانچیں|আবার যাচাই করুন|மீண்டும் சரிபார்|మళ్లీ తనిఖీ చేయండి|फेरि जाँच्नुहोस्
App files saved|Archivos de la aplicación guardados|Fichiers de l’application enregistrés|ऐप फ़ाइलें सहेजी गईं|ایپ کی فائلیں محفوظ|অ্যাপের ফাইল সংরক্ষিত|செயலிக் கோப்புகள் சேமிக்கப்பட்டன|యాప్ ఫైల్‌లు సేవ్ అయ్యాయి|एप फाइल सुरक्षित
Open online to save app files|Conéctate para guardar la aplicación|Connectez-vous pour enregistrer l’application|ऐप फ़ाइलें सहेजने के लिए ऑनलाइन खोलें|ایپ محفوظ کرنے کے لیے آن لائن کھولیں|অ্যাপ সংরক্ষণ করতে অনলাইনে খুলুন|செயலியைச் சேமிக்க இணையத்தில் திறக்கவும்|యాప్ సేవ్ చేయడానికి ఆన్‌లైన్‌లో తెరవండి|एप सुरक्षित गर्न अनलाइन खोल्नुहोस्
Selected project and site saved|Proyecto y sitio seleccionados guardados|Projet et site sélectionnés enregistrés|चुना प्रोजेक्ट और स्थल सहेजे गए|منتخب منصوبہ اور مقام محفوظ|নির্বাচিত প্রকল্প ও স্থান সংরক্ষিত|தேர்ந்த திட்டமும் தளமும் சேமிக்கப்பட்டன|ఎంచుకున్న ప్రాజెక్ట్ మరియు స్థలం సేవ్ అయ్యాయి|छानिएको परियोजना र स्थल सुरक्षित
Choose a project and site while online|Elige proyecto y sitio estando conectado|Choisissez un projet et un site en ligne|ऑनलाइन रहते प्रोजेक्ट और स्थल चुनें|آن لائن منصوبہ اور مقام منتخب کریں|অনলাইনে প্রকল্প ও স্থান বেছে নিন|இணையத்தில் திட்டத்தையும் தளத்தையும் தேர்ந்தெடுக்கவும்|ఆన్‌లైన్‌లో ప్రాజెక్ట్ మరియు స్థలం ఎంచుకోండి|अनलाइन हुँदा परियोजना र स्थल छान्नुहोस्
Device saving works|El guardado en el dispositivo funciona|L’enregistrement sur l’appareil fonctionne|डिवाइस पर सहेजना काम करता है|آلے پر محفوظ کرنا فعال|ডিভাইসে সংরক্ষণ কাজ করছে|சாதனத்தில் சேமிப்பு இயங்குகிறது|పరికరంలో సేవ్ చేయడం పనిచేస్తోంది|उपकरणमा सुरक्षित गर्न सकिन्छ
Device saving has not been verified|No se ha verificado el guardado local|Enregistrement local non vérifié|डिवाइस पर सहेजना सत्यापित नहीं हुआ|آلے پر محفوظ کرنے کی تصدیق نہیں ہوئی|ডিভাইসে সংরক্ষণ যাচাই হয়নি|சாதனச் சேமிப்பு சரிபார்க்கப்படவில்லை|పరికరంలో సేవ్ చేయడం ధృవీకరించబడలేదు|उपकरणमा सुरक्षित हुने जाँच भएको छैन
Last account sync|Última sincronización de cuenta|Dernière synchronisation du compte|अंतिम खाता सिंक|آخری اکاؤنٹ ہم آہنگی|সর্বশেষ অ্যাকাউন্ট সিঙ্ক|கடைசி கணக்கு ஒத்திசைவு|చివరి ఖాతా సింక్|अन्तिम खाता सिङ्क
Not synced yet|Aún no sincronizado|Pas encore synchronisé|अभी सिंक नहीं हुआ|ابھی ہم آہنگ نہیں ہوا|এখনও সিঙ্ক হয়নি|இன்னும் ஒத்திசைக்கப்படவில்லை|ఇంకా సింక్ కాలేదు|अझै सिङ्क भएको छैन
Resolve the draft conflict before syncing|Resuelve el conflicto antes de sincronizar|Résolvez le conflit avant synchronisation|सिंक से पहले ड्राफ्ट का टकराव सुलझाएँ|ہم آہنگی سے پہلے مسودے کا تضاد حل کریں|সিঙ্কের আগে খসড়ার দ্বন্দ্ব সমাধান করুন|ஒத்திசைவுக்கு முன் வரைவு முரண்பாட்டைத் தீர்க்கவும்|సింక్ ముందు డ్రాఫ్ట్ వైరుధ్యం పరిష్కరించండి|सिङ्कअघि मस्यौदाको विवाद मिलाउनुहोस्
Latest changes have not reached your account|Los últimos cambios no llegaron a tu cuenta|Les dernières modifications ne sont pas synchronisées|नए बदलाव खाते तक नहीं पहुँचे|تازہ تبدیلیاں اکاؤنٹ تک نہیں پہنچیں|সাম্প্রতিক পরিবর্তন অ্যাকাউন্টে পৌঁছায়নি|சமீப மாற்றங்கள் கணக்கை அடையவில்லை|తాజా మార్పులు ఖాతాకు చేరలేదు|पछिल्ला परिवर्तन खातामा पुगेका छैनन्
Reports needing changes|Informes que necesitan cambios|Rapports à corriger|सुधार की ज़रूरत वाली रिपोर्ट|اصلاح کی ضرورت والی رپورٹس|সংশোধন প্রয়োজন এমন প্রতিবেদন|திருத்தம் தேவைப்படும் அறிக்கைகள்|మార్పులు అవసరమైన నివేదికలు|सुधार चाहिने प्रतिवेदन
Start correction|Iniciar corrección|Commencer la correction|सुधार शुरू करें|اصلاح شروع کریں|সংশোধন শুরু করুন|திருத்தத்தைத் தொடங்கு|సవరణ ప్రారంభించండి|सुधार सुरु गर्नुहोस्
Loading correction requests…|Cargando solicitudes de corrección…|Chargement des demandes de correction…|सुधार अनुरोध लोड हो रहे हैं…|اصلاح کی درخواستیں لوڈ ہو رہی ہیں…|সংশোধনের অনুরোধ লোড হচ্ছে…|திருத்தக் கோரிக்கைகள் ஏற்றப்படுகின்றன…|సవరణ అభ్యర్థనలు లోడ్ అవుతున్నాయి…|सुधार अनुरोध लोड हुँदैछन्…
No reports currently need corrections.|Ningún informe necesita correcciones.|Aucun rapport à corriger actuellement.|अभी किसी रिपोर्ट में सुधार नहीं चाहिए।|فی الحال کسی رپورٹ میں اصلاح درکار نہیں۔|এখন কোনো প্রতিবেদনে সংশোধন প্রয়োজন নেই।|தற்போது திருத்த வேண்டிய அறிக்கைகள் இல்லை.|ప్రస్తుతం సవరణలు అవసరమైన నివేదికలు లేవు.|अहिले कुनै प्रतिवेदनमा सुधार चाहिँदैन।
Review the instructions below, then submit a linked correction.|Revisa las instrucciones y envía una corrección vinculada.|Lisez les instructions puis soumettez une correction liée.|नीचे निर्देश पढ़ें, फिर जुड़ी सुधार रिपोर्ट जमा करें।|نیچے ہدایات پڑھیں، پھر منسلک اصلاح جمع کریں۔|নিচের নির্দেশ পড়ে সংযুক্ত সংশোধন জমা দিন।|கீழே உள்ள வழிமுறைகளைப் படித்து இணைத்த திருத்தத்தைச் சமர்ப்பிக்கவும்.|దిగువ సూచనలు చదివి అనుసంధాన సవరణ సమర్పించండి.|तलका निर्देशन पढी जोडिएको सुधार बुझाउनुहोस्।
Device storage failed. Export a backup before closing this page.|Falló el almacenamiento. Exporta una copia antes de cerrar.|Échec du stockage local. Exportez une sauvegarde avant de fermer.|डिवाइस में सहेजना विफल। पेज बंद करने से पहले बैकअप लें।|آلے پر محفوظ کرنا ناکام۔ صفحہ بند کرنے سے پہلے بیک اپ لیں۔|ডিভাইসে সংরক্ষণ ব্যর্থ। পাতা বন্ধের আগে ব্যাকআপ নিন।|சாதனச் சேமிப்பு தோல்வி. மூடும் முன் காப்பு எடுக்கவும்.|పరికర నిల్వ విఫలమైంది. పేజీ మూసే ముందు బ్యాకప్ తీసుకోండి.|उपकरणमा सुरक्षित भएन। पृष्ठ बन्द गर्नुअघि ब्याकअप लिनुहोस्।
Incorrect username or password.|Usuario o contraseña incorrectos.|Identifiant ou mot de passe incorrect.|गलत उपयोगकर्ता नाम या पासवर्ड।|صارف نام یا پاس ورڈ غلط ہے۔|ভুল ব্যবহারকারীর নাম বা পাসওয়ার্ড।|பயனர்பெயர் அல்லது கடவுச்சொல் தவறு.|వినియోగదారు పేరు లేదా పాస్‌వర్డ్ తప్పు.|प्रयोगकर्ता नाम वा पासवर्ड गलत छ।
Please sign in again.|Inicia sesión de nuevo.|Veuillez vous reconnecter.|फिर लॉग इन करें।|دوبارہ لاگ ان کریں۔|আবার লগ ইন করুন।|மீண்டும் உள்நுழையவும்.|మళ్లీ లాగిన్ చేయండి.|फेरि लग इन गर्नुहोस्।
Session expired. Refresh the page and try again.|Sesión caducada. Actualiza y vuelve a intentar.|Session expirée. Actualisez et réessayez.|सत्र समाप्त। पेज रीफ़्रेश करके फिर प्रयास करें।|سیشن ختم۔ صفحہ تازہ کرکے دوبارہ کوشش کریں۔|সেশনের মেয়াদ শেষ। রিফ্রেশ করে আবার চেষ্টা করুন।|அமர்வு முடிந்தது. புதுப்பித்து மீண்டும் முயலவும்.|సెషన్ ముగిసింది. రిఫ్రెష్ చేసి మళ్లీ ప్రయత్నించండి.|सत्र सकियो। ताजा गरी फेरि प्रयास गर्नुहोस्।
Edit profile|Editar perfil|Modifier le profil|प्रोफ़ाइल संपादित करें|پروفائل میں ترمیم کریں|প্রোফাইল সম্পাদনা করুন|சுயவிவரத்தைத் திருத்து|ప్రొఫైల్ సవరించండి|प्रोफाइल सच्याउनुहोस्
Evidence from the field.|Evidencia del campo.|Des preuves du terrain.|फ़ील्ड से साक्ष्य।|فیلڈ سے ثبوت۔|মাঠ থেকে প্রমাণ।|களத்திலிருந்து ஆதாரம்.|క్షేత్రం నుండి ఆధారాలు.|स्थलबाट प्रमाण।
No activities match these filters.|Ninguna actividad coincide con estos filtros.|Aucune activité ne correspond aux filtres.|इन फ़िल्टर से कोई गतिविधि नहीं मिली।|ان فلٹرز سے کوئی سرگرمی نہیں ملی۔|এই ফিল্টারে কোনো কার্যক্রম মেলেনি।|இந்த வடிகட்டிகளில் செயல்பாடுகள் இல்லை.|ఈ ఫిల్టర్‌లకు కార్యకలాపాలు లేవు.|यी फिल्टरमा गतिविधि भेटिएन।
Reports stay on this device until uploaded.|Los informes quedan en este dispositivo hasta subirlos.|Les rapports restent sur cet appareil avant leur envoi.|अपलोड तक रिपोर्ट इसी डिवाइस पर रहेंगी।|اپ لوڈ تک رپورٹس اسی آلے پر رہیں گی۔|আপলোড না হওয়া পর্যন্ত প্রতিবেদন এই ডিভাইসে থাকবে।|பதிவேற்றும் வரை அறிக்கைகள் இந்தச் சாதனத்தில் இருக்கும்.|అప్‌లోడ్ అయ్యే వరకు నివేదికలు ఈ పరికరంలో ఉంటాయి.|अपलोड नभएसम्म प्रतिवेदन यसै उपकरणमा रहन्छन्।
Save AI criteria|Guardar criterios IA|Enregistrer les critères IA|AI मानदंड सहेजें|AI معیار محفوظ کریں|AI মানদণ্ড সংরক্ষণ করুন|AI அளவுகோல்களைச் சேமி|AI ప్రమాణాలు సేవ్ చేయండి|AI मापदण्ड सुरक्षित गर्नुहोस्
Loading profile…|Cargando perfil…|Chargement du profil…|प्रोफ़ाइल लोड हो रही है…|پروفائل لوڈ ہو رہی ہے…|প্রোফাইল লোড হচ্ছে…|சுயவிவரம் ஏற்றப்படுகிறது…|ప్రొఫైల్ లోడ్ అవుతోంది…|प्रोफाइल लोड हुँदैछ…
Projects, recent reports and review feedback in one place.|Proyectos, informes recientes y comentarios en un solo lugar.|Projets, rapports récents et retours au même endroit.|प्रोजेक्ट, हाल की रिपोर्ट और समीक्षा एक जगह।|منصوبے، حالیہ رپورٹس اور جائزے کی رائے ایک جگہ۔|প্রকল্প, সাম্প্রতিক প্রতিবেদন ও পর্যালোচনা এক জায়গায়।|திட்டங்கள், சமீபத்திய அறிக்கைகள் மற்றும் கருத்துகள் ஒரே இடத்தில்.|ప్రాజెక్ట్‌లు, ఇటీవలి నివేదికలు మరియు సమీక్ష ఒకే చోట.|परियोजना, हालका प्रतिवेदन र समीक्षा एकै ठाउँमा।
Photo location verification|Verificación de ubicación de fotos|Vérification de la position des photos|फ़ोटो स्थान सत्यापन|تصویر کے مقام کی تصدیق|ছবির অবস্থান যাচাই|புகைப்பட இருப்பிடச் சரிபார்ப்பு|ఫోటో స్థానం ధృవీకరణ|फोटो स्थान प्रमाणीकरण
Capture optional browser location|Capturar ubicación opcional|Relever la position facultative|वैकल्पिक ब्राउज़र स्थान लें|اختیاری براؤزر مقام لیں|ঐচ্ছিক ব্রাউজার অবস্থান নিন|விருப்ப உலாவி இருப்பிடத்தைப் பெறு|ఐచ్ఛిక బ్రౌజర్ స్థానం పొందండి|वैकल्पिक ब्राउजर स्थान लिनुहोस्
Correct this report and replace photos|Corregir informe y cambiar fotos|Corriger le rapport et remplacer les photos|रिपोर्ट सुधारें और फ़ोटो बदलें|رپورٹ درست کریں اور تصاویر بدلیں|প্রতিবেদন সংশোধন ও ছবি পরিবর্তন করুন|அறிக்கையைத் திருத்தி புகைப்படங்களை மாற்று|నివేదిక సవరించి ఫోటోలు మార్చండి|प्रतिवेदन सच्याई फोटो बदल्नुहोस्
Mark read|Marcar como leído|Marquer comme lu|पढ़ा हुआ चिह्नित करें|پڑھا ہوا نشان لگائیں|পড়া হয়েছে চিহ্নিত করুন|படித்ததாகக் குறி|చదివినట్లు గుర్తించండి|पढिएको चिन्ह लगाउनुहोस्
Retry saved submission →|Reintentar envío guardado →|Réessayer l’envoi enregistré →|सहेजी रिपोर्ट फिर भेजें →|محفوظ رپورٹ دوبارہ بھیجیں ←|সংরক্ষিত প্রতিবেদন আবার পাঠান →|சேமித்த அறிக்கையை மீண்டும் அனுப்பு →|సేవ్ చేసిన నివేదిక మళ్లీ పంపండి →|सुरक्षित प्रतिवेदन पुनः पठाउनुहोस् →
Saving / sending report…|Guardando / enviando informe…|Enregistrement / envoi du rapport…|रिपोर्ट सहेजी / भेजी जा रही है…|رپورٹ محفوظ / ارسال ہو رہی ہے…|প্রতিবেদন সংরক্ষণ / পাঠানো হচ্ছে…|அறிக்கை சேமிக்கப்படுகிறது / அனுப்பப்படுகிறது…|నివేదిక సేవ్ / పంపబడుతోంది…|प्रतिवेदन सुरक्षित / पठाइँदैछ…
Edit queued report|Editar informe en cola|Modifier le rapport en attente|कतार की रिपोर्ट संपादित करें|قطار کی رپورٹ میں ترمیم کریں|সারির প্রতিবেদন সম্পাদনা করুন|வரிசை அறிக்கையைத் திருத்து|క్యూలోని నివేదిక సవరించండి|लामको प्रतिवेदन सच्याउनुहोस्
Needs changes|Necesita cambios|Modifications nécessaires|बदलाव चाहिए|تبدیلیاں درکار|পরিবর্তন প্রয়োজন|மாற்றங்கள் தேவை|మార్పులు అవసరం|परिवर्तन आवश्यक
Waiting to sync|Pendiente de sincronizar|En attente de synchronisation|सिंक की प्रतीक्षा|ہم آہنگی کا انتظار|সিঙ্কের অপেক্ষায়|ஒத்திசைவுக்குக் காத்திருக்கிறது|సింక్ కోసం వేచి ఉంది|सिङ्कको प्रतीक्षामा
{n} reports waiting on this device|{n} informes pendientes en este dispositivo|{n} rapports en attente sur cet appareil|इस डिवाइस पर {n} रिपोर्ट प्रतीक्षा में|اس آلے پر {n} رپورٹس منتظر|এই ডিভাইসে {n} প্রতিবেদন অপেক্ষায়|இந்தச் சாதனத்தில் {n} அறிக்கைகள் காத்திருக்கின்றன|ఈ పరికరంలో {n} నివేదికలు వేచి ఉన్నాయి|यस उपकरणमा {n} प्रतिवेदन बाँकी
{n} photos saved|{n} fotos guardadas|{n} photos enregistrées|{n} फ़ोटो सहेजी गईं|{n} تصاویر محفوظ|{n} ছবি সংরক্ষিত|{n} புகைப்படங்கள் சேமிக்கப்பட்டன|{n} ఫోటోలు సేవ్ అయ్యాయి|{n} फोटो सुरक्षित
Remove photo {n}|Quitar foto {n}|Supprimer la photo {n}|फ़ोटो {n} हटाएँ|تصویر {n} ہٹائیں|ছবি {n} সরান|புகைப்படம் {n} நீக்கு|ఫోటో {n} తొలగించండి|फोटो {n} हटाउनुहोस्
Preview photo {n}|Vista previa de foto {n}|Aperçu de la photo {n}|फ़ोटो {n} देखें|تصویر {n} دیکھیں|ছবি {n} দেখুন|புகைப்படம் {n} முன்னோட்டம்|ఫోటో {n} చూడండి|फोटो {n} हेर्नुहोस्
Replace photo {n}|Cambiar foto {n}|Remplacer la photo {n}|फ़ोटो {n} बदलें|تصویر {n} بدلیں|ছবি {n} পরিবর্তন করুন|புகைப்படம் {n} மாற்று|ఫోటో {n} మార్చండి|फोटो {n} बदल्नुहोस्
{n} reports|{n} informes|{n} rapports|{n} रिपोर्ट|{n} رپورٹس|{n} প্রতিবেদন|{n} அறிக்கைகள்|{n} నివేదికలు|{n} प्रतिवेदन
{n} activities loaded.|{n} actividades cargadas.|{n} activités chargées.|{n} गतिविधियाँ लोड हुईं।|{n} سرگرمیاں لوڈ ہوئیں۔|{n} কার্যক্রম লোড হয়েছে।|{n} செயல்பாடுகள் ஏற்றப்பட்டன.|{n} కార్యకలాపాలు లోడ్ అయ్యాయి.|{n} गतिविधि लोड भए।`;
  for(const row of (rows+'\n'+extraRows).split('\n')){const values=row.split('|');if(values.length!==codes.length)throw Error('Incomplete language entry: '+values[0]);dictionary[values[0]]=Object.fromEntries(codes.map((code,i)=>[code,values[i]]));}
  let language='en';try{language=localStorage.getItem('fieldmrv.language')||'en';}catch(_){}if(!locales[language])language='en';
  const originals=new WeakMap(), attributes=new WeakMap();
  const t=(text)=>{
    if(dictionary[text])return dictionary[text][language];
    for(const template of Object.keys(dictionary).filter(key=>key.includes('{n}'))){
      const [before,after]=template.split('{n}');
      if(text.startsWith(before)&&text.endsWith(after)){
        const number=text.slice(before.length,after.length?-after.length:undefined);
        if(/^\d+$/.test(number))return dictionary[template][language].replace('{n}',number);
      }
    }
    return text;
  };
  const excluded='script,style,code,pre,textarea,input,[translate="no"],.brand,#language-select,#site option:not([value=""]),#project option:not([value=""]),#location-site option:not([value=""]),#person option,dd';
  function translateNode(node){
    if(node.nodeType===Node.TEXT_NODE){
      if(!node.parentElement||node.parentElement.closest(excluded))return;
      const current=node.textContent,old=originals.get(node),source=old&&current===old.rendered?old.source:current;
      const trimmed=source.trim(),rendered=trimmed?source.replace(trimmed,t(trimmed)):source;
      originals.set(node,{source,rendered});if(current!==rendered)node.textContent=rendered;
    }else if(node.nodeType===Node.ELEMENT_NODE&&!node.matches(excluded)){
      for(const attr of ['placeholder','aria-label','title','data-label'])if(node.hasAttribute(attr)){
        const records=attributes.get(node)||{},current=node.getAttribute(attr),old=records[attr],source=old&&current===old.rendered?old.source:current,rendered=t(source);
        records[attr]={source,rendered};attributes.set(node,records);if(current!==rendered)node.setAttribute(attr,rendered);
      }
      for(const child of [...node.childNodes])translateNode(child);
    }
  }
  let observer;
  function apply(){observer?.disconnect();document.documentElement.lang=language;document.documentElement.dir=language==='ur'?'rtl':'ltr';translateNode(document.body);observer?.observe(document.body,{childList:true,characterData:true,subtree:true});}
  window.FieldMRVLanguage={t,set(code){if(!locales[code])return;language=code;try{localStorage.setItem('fieldmrv.language',code);}catch(_){}const picker=document.getElementById('language-select');if(picker)picker.value=code;apply();},get:()=>language,locales};
  const header=document.querySelector('header');if(header){
    const controls=document.createElement('div');controls.className='language-controls';
    if(document.querySelector('meta[name=csrf-token]')&&!['/login','/forgot-password'].includes(location.pathname)&&!location.pathname.startsWith('/reset-password/')&&!location.pathname.startsWith('/signup/')){const a=document.createElement('a');a.href='/people';a.textContent='People & profiles';controls.append(a);}
    const label=document.createElement('label');label.textContent='Language';const select=document.createElement('select');select.id='language-select';select.setAttribute('aria-label','Language');select.translate=false;
    select.append(...Object.entries(locales).map(([code,name])=>new Option(name,code)));select.value=language;select.onchange=()=>window.FieldMRVLanguage.set(select.value);label.append(select);controls.append(label);header.append(controls);
  }
  let scheduled=false;observer=new MutationObserver(()=>{if(!scheduled){scheduled=true;requestAnimationFrame(()=>{scheduled=false;apply();});}});apply();
})();
