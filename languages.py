"""Language selection, script hints and offline shop replies."""

from catalog_locales import FAQ_CUES, FAQ_REPLIES
from faq import contains, words
import localized_routes as route_replies

LANGUAGES = {
    "en": "English", "as": "Assamese", "bn": "Bengali", "brx": "Bodo", "doi": "Dogri",
    "gu": "Gujarati", "hi": "Hindi", "kn": "Kannada", "ks": "Kashmiri", "kok": "Konkani",
    "mai": "Maithili", "ml": "Malayalam", "mni": "Manipuri (Meitei)", "mr": "Marathi",
    "ne": "Nepali", "or": "Odia", "pa": "Punjabi", "sa": "Sanskrit", "sat": "Santali",
    "sd": "Sindhi", "ta": "Tamil", "te": "Telugu", "ur": "Urdu",
}
RTL = {"ks", "sd", "ur"}
PRODUCTS_QUESTION = "What snacks do you sell?"
DELIVERY_QUESTION = "How long does delivery take?"
SCRIPTS = (
    (0x0980, 0x09FF, "bn"), (0x0A00, 0x0A7F, "pa"), (0x0A80, 0x0AFF, "gu"),
    (0x0B00, 0x0B7F, "or"), (0x0B80, 0x0BFF, "ta"), (0x0C00, 0x0C7F, "te"),
    (0x0C80, 0x0CFF, "kn"), (0x0D00, 0x0D7F, "ml"), (0xABC0, 0xABFF, "mni"),
    (0x1C50, 0x1C7F, "sat"), (0x0600, 0x06FF, "ur"), (0x0900, 0x097F, "hi"),
)
HINTS = {
    "as": ("ৰ", "ৱ", "আপোনালোক"), "mr": ("तुमच्याकडे", "आहे", "काय", "किती", "डिलिव्हरीला"),
    "ne": ("तपाईं", "हुन्छ", "कति"), "mai": ("अछि", "अहाँ"), "sa": ("अस्ति", "किम्"),
    "doi": ("तुसें", "तुसां"), "kok": ("तुमकां", "आसा"), "brx": ("नोंथां", "गोनां"),
    "sd": ("آهي", "توهان"), "ks": ("چھُ", "تُہۍ"),
}
ROMAN_HINDI = ("kitne din", "mera order", "kya milta hai", "kya bechte ho", "order nahi aaya")
ORDER_ISSUE = {
    "hi": ("मेरा ऑर्डर नहीं आया", "ऑर्डर अभी तक नहीं आया", "order nahi aaya"),
    "bn": ("অর্ডার আসেনি", "অর্ডার পাইনি"),
    "ta": ("ஆர்டர் வரவில்லை", "ஆர்டர் கிடைக்கவில்லை"),
    "te": ("ఆర్డర్ రాలేదు",), "mr": ("ऑर्डर आली नाही", "ऑर्डर मिळाली नाही"),
    "gu": ("ઓર્ડર મળ્યો નથી",), "kn": ("ಆರ್ಡರ್ ಬಂದಿಲ್ಲ",), "ml": ("ഓർഡർ ലഭിച്ചില്ല",),
    "pa": ("ਆਰਡਰ ਨਹੀਂ ਆਇਆ",), "or": ("ଅର୍ଡର ଆସିନାହିଁ",), "ur": ("آرڈر نہیں آیا",),
    "as": ("অৰ্ডাৰ পোৱা নাই",),
}
HANDOFF = {
    "hi": "माफ़ कीजिए, आपको परेशानी हुई। आपकी बात हमारी सहायता टीम को भेज दी गई है।",
    "bn": "আপনার অসুবিধার জন্য দুঃখিত। আপনার বার্তা আমাদের সহায়তা দলকে পাঠিয়েছি।",
    "ta": "உங்களுக்கு ஏற்பட்ட சிரமத்திற்கு வருந்துகிறேன். உங்கள் செய்தியை ஆதரவுக் குழுவிற்கு அனுப்பியுள்ளேன்.",
    "te": "మీకు కలిగిన ఇబ్బందికి క్షమించండి. మీ సందేశాన్ని మా సహాయ బృందానికి పంపాను.",
    "mr": "तुम्हाला झालेल्या त्रासाबद्दल दिलगीर आहे. तुमचा संदेश आमच्या मदत टीमकडे पाठवला आहे.",
    "gu": "તમને થયેલી તકલીફ માટે માફ કરશો. તમારો સંદેશ અમારી સહાય ટીમને મોકલ્યો છે.",
    "kn": "ನಿಮಗೆ ಆದ ತೊಂದರೆಗೆ ಕ್ಷಮಿಸಿ. ನಿಮ್ಮ ಸಂದೇಶವನ್ನು ನಮ್ಮ ಸಹಾಯ ತಂಡಕ್ಕೆ ಕಳುಹಿಸಲಾಗಿದೆ.",
    "ml": "നിങ്ങൾക്കുണ്ടായ ബുദ്ധിമുട്ടിൽ ഖേദിക്കുന്നു. നിങ്ങളുടെ സന്ദേശം സഹായ ടീമിന് അയച്ചിട്ടുണ്ട്.",
    "pa": "ਤੁਹਾਨੂੰ ਹੋਈ ਪਰੇਸ਼ਾਨੀ ਲਈ ਮਾਫ਼ ਕਰਨਾ। ਤੁਹਾਡਾ ਸੁਨੇਹਾ ਸਾਡੀ ਸਹਾਇਤਾ ਟੀਮ ਨੂੰ ਭੇਜ ਦਿੱਤਾ ਹੈ।",
    "or": "ଆପଣଙ୍କ ଅସୁବିଧା ପାଇଁ ଦୁଃଖିତ। ଆପଣଙ୍କ ସନ୍ଦେଶ ଆମ ସହାୟତା ଟିମକୁ ପଠାଇଛି।",
    "ur": "آپ کو ہونے والی پریشانی کے لیے معذرت۔ آپ کا پیغام ہماری سپورٹ ٹیم کو بھیج دیا ہے۔",
    "as": "আপুনি পোৱা অসুবিধাৰ বাবে দুঃখিত। আপোনাৰ বাৰ্তাটো আমাৰ সহায়তা দললৈ পঠিয়াইছোঁ।",
}
ORDER_OFFERS = {
    "hi": "माफ़ कीजिए, आपके ऑर्डर में परेशानी हुई। हमारी सहायता टीम इस पर मदद कर सकती है।",
    "bn": "আপনার অর্ডারে সমস্যার জন্য দুঃখিত। আমাদের সহায়তা দল এটি দেখতে পারে।",
    "ta": "உங்கள் ஆர்டரில் ஏற்பட்ட சிரமத்திற்கு வருந்துகிறேன். எங்கள் ஆதரவுக் குழு உதவ முடியும்.",
    "ur": "آپ کے آرڈر میں مسئلے کے لیے معذرت۔ ہماری ٹیم اس میں مدد کر سکتی ہے۔",
}
ORDER_PICKERS = {
    "hi": ("यह किस ऑर्डर के बारे में है? नीचे से चुनें।", "इनमें से कोई नहीं"),
    "bn": ("এটি কোন অর্ডারের বিষয়ে? নিচে বেছে নিন।", "এর কোনোটিই নয়"),
    "ta": ("இது எந்த ஆர்டரைப் பற்றியது? கீழே தேர்வு செய்யுங்கள்.", "இவற்றில் எதுவுமில்லை"),
    "te": ("ఇది ఏ ఆర్డర్ గురించి? కింద ఎంచుకోండి.", "వీటిలో ఏదీ కాదు"),
    "mr": ("हे कोणत्या ऑर्डरबद्दल आहे? खाली निवडा.", "यापैकी कोणतेही नाही"),
    "gu": ("આ કયા ઓર્ડર વિશે છે? નીચેથી પસંદ કરો.", "આમાંથી કોઈ નહીં"),
    "kn": ("ಇದು ಯಾವ ಆರ್ಡರ್ ಬಗ್ಗೆ? ಕೆಳಗೆ ಆಯ್ಕೆ ಮಾಡಿ.", "ಇವುಗಳಲ್ಲಿ ಯಾವುದೂ ಇಲ್ಲ"),
    "ml": ("ഇത് ഏത് ഓർഡറിനെക്കുറിച്ചാണ്? താഴെ തിരഞ്ഞെടുക്കുക.", "ഇവയൊന്നുമല്ല"),
    "pa": ("ਇਹ ਕਿਹੜੇ ਆਰਡਰ ਬਾਰੇ ਹੈ? ਹੇਠਾਂ ਚੁਣੋ।", "ਇਨ੍ਹਾਂ ਵਿੱਚੋਂ ਕੋਈ ਨਹੀਂ"),
    "or": ("ଏହା କେଉଁ ଅର୍ଡର ବିଷୟରେ? ତଳେ ବାଛନ୍ତୁ।", "ଏଥିରୁ କୌଣସିଟି ନୁହେଁ"),
    "ur": ("یہ کس آرڈر کے بارے میں ہے؟ نیچے سے منتخب کریں۔", "ان میں سے کوئی نہیں"),
    "as": ("এইটো কোনটো অৰ্ডাৰৰ বিষয়ে? তলত বাছক।", "ইয়াৰে এটাও নহয়"),
}
OFF_TOPIC = {
    "hi": "मैं इस दुकान के स्नैक्स, सामग्री, डिलीवरी और वापसी के बारे में मदद कर सकता हूँ।",
    "bn": "আমি এই দোকানের স্ন্যাকস, উপকরণ, ডেলিভারি ও ফেরত নিয়ে সাহায্য করতে পারি।",
    "ta": "இந்தக் கடையின் தின்பண்டங்கள், பொருட்கள், டெலிவரி மற்றும் திருப்பி அனுப்புதல் பற்றி உதவ முடியும்.",
    "ur": "میں اس دکان کے اسنیکس، اجزا، ڈیلیوری اور واپسی کے بارے میں مدد کر سکتا ہوں۔",
}
EXTRA_ALIASES = {
    "brx": ("स्नेक्स", "डेलिभारि|डेलिभारी"),
    "doi": ("स्नैक्स|नाश्ता", "डिलीवरी|किन्ने दिन"),
    "ks": ("ناشتہ|سنیکس", "ڈِلیوری|ڈیلیوری"),
    "kok": ("स्नॅक्स|खाण", "डिलिव्हरी|कितले दीस"),
    "mai": ("नाश्ता|स्नैक्स", "डिलिवरी|कतेक दिन"),
    "mni": ("ꯁ꯭ꯅꯦꯛꯁ", "ꯗꯦꯂꯤꯚꯔꯤ"),
    "ne": ("खाजा|कुन खाजा", "डेलिभरी|कति दिन"),
    "sa": ("अल्पाहार", "वितरणम्"),
    "sat": ("ᱡᱚᱢᱟᱜ", "ᱰᱮᱞᱤᱵᱷᱟᱨᱤ"),
    "sd": ("ناشتو|سنئڪس", "ڊليوري|ڪيترا ڏينهن"),
}
SAFETY = {
    "hi": {
        "urgent": "मुझे खेद है कि आपको यह परेशानी हो रही है। अगर साँस लेने में दिक्कत है या गंभीर एलर्जी की आशंका है, तो तुरंत आपातकालीन चिकित्सा सहायता लें।",
        "health": "मुझे खेद है। मैं यह नहीं बता सकता कि यह खाना आपके लिए सुरक्षित है या नहीं। पैक का लेबल देखें और निजी सलाह के लिए स्वास्थ्य विशेषज्ञ से बात करें।",
    },
    "bn": {
        "urgent": "আপনার কষ্টের জন্য দুঃখিত। শ্বাস নিতে কষ্ট হলে বা গুরুতর অ্যালার্জির আশঙ্কা থাকলে এখনই জরুরি চিকিৎসা সহায়তা নিন।",
        "health": "দুঃখিত, এই খাবার আপনার জন্য নিরাপদ কি না বলতে পারি না। প্যাকেটের লেবেল দেখুন এবং ব্যক্তিগত পরামর্শের জন্য স্বাস্থ্যকর্মীর সঙ্গে কথা বলুন।",
    },
    "ta": {
        "urgent": "உங்களுக்கு ஏற்பட்ட சிரமத்திற்கு வருந்துகிறேன். மூச்சுத் திணறல் இருந்தால் அல்லது தீவிர ஒவ்வாமை என்று சந்தேகித்தால் உடனே அவசர மருத்துவ உதவியை நாடுங்கள்.",
        "health": "இந்த உணவு உங்களுக்குப் பாதுகாப்பானதா என்று என்னால் சொல்ல முடியாது. பொட்டலத்தின் லேபிளைப் பார்த்து, தனிப்பட்ட ஆலோசனைக்கு மருத்துவ நிபுணரை அணுகுங்கள்.",
    },
}
LOCAL_SAFETY_PHRASES = {
    "urgent": ("साँस लेने में दिक्कत", "सांस नहीं ले पा", "শ্বাস নিতে কষ্ট", "மூச்சுத் திணறல்"),
    "health": ("मुझे एलर्जी है", "मेरी एलर्जी", "गर्भावस्था", "गर्भवती", "मधुमेह", "सीलिएक",
               "আমার অ্যালার্জি আছে", "গর্ভাবস্থা", "ডায়াবেটিস", "எனக்கு ஒவ்வாமை", "கர்ப்பம்"),
}

# Each row has product and delivery phrases, then a scope reply, product reply and delivery reply.
OFFLINE = {
    "ne": ("कुन खाजा|कस्ता खाजा", "डेलिभरी|कति दिन",
           "म पसलका खाजा, सामग्री र डेलिभरीबारे सहयोग गर्न सक्छु।",
           "एप्पल सिनामन ओट बाइट्स र सी साल्ट मिलेट क्रिस्प्स उपलब्ध छन्।",
           "डेलिभरी उपलब्ध हुने क्षेत्रमा पठाएपछि ३–५ कार्यदिन लाग्छ।"),
    "hi": ("कौन से स्नैक्स|क्या बेचते|क्या मिलता|kya bechte ho|kya milta hai", "डिलीवरी|कब आएगा|kitne din",
           "मैं स्नैक्स और डिलीवरी के बारे में मदद कर सकता हूँ। दूसरे सवाल के लिए हमारी टीम से पूछें।",
           "हमारे पास सेब-दालचीनी ओट बाइट्स और सी सॉल्ट मिलेट क्रिस्प्स हैं।",
           "पार्सल भेजने के बाद डिलीवरी में 3–5 कार्यदिवस लगते हैं।"),
    "bn": ("কী কী স্ন্যাকস|কোন স্ন্যাকস", "ডেলিভারি|কত দিন",
           "আমি স্ন্যাকস ও ডেলিভারি নিয়ে সাহায্য করতে পারি। অন্য প্রশ্নের জন্য আমাদের টিমকে জিজ্ঞাসা করুন।",
           "আমাদের আছে আপেল-দারুচিনি ওট বাইটস ও সি সল্ট মিলেট ক্রিস্পস।",
           "পাঠানোর পর ডেলিভারিতে ৩–৫ কর্মদিবস লাগে।"),
    "ta": ("என்ன தின்பண்டங்கள்|என்ன ஸ்நாக்ஸ்", "டெலிவரி|எத்தனை நாட்கள்",
           "தின்பண்டங்கள் மற்றும் டெலிவரி பற்றி உதவ முடியும். மற்ற கேள்விகளுக்கு எங்கள் குழுவிடம் கேளுங்கள்.",
           "ஆப்பிள் இலவங்கப்பட்டை ஓட் பைட்ஸ் மற்றும் கடல் உப்பு மில்லெட் கிரிஸ்ப்ஸ் கிடைக்கும்.",
           "அனுப்பிய பிறகு டெலிவரிக்கு 3–5 வேலை நாட்கள் ஆகும்."),
    "te": ("ఏ స్నాక్స్|ఎలాంటి స్నాక్స్", "డెలివరీ|ఎన్ని రోజులు",
           "స్నాక్స్, డెలివరీ గురించి సహాయం చేయగలను. ఇతర ప్రశ్నలకు మా బృందాన్ని అడగండి.",
           "ఆపిల్ సినమన్ ఓట్ బైట్స్, సీ సాల్ట్ మిల్లెట్ క్రిస్ప్స్ అందుబాటులో ఉన్నాయి.",
           "పంపిన తర్వాత డెలివరీకి 3–5 పని రోజులు పడతాయి."),
    "mr": ("कोणते स्नॅक्स|काय विकता", "डिलिव्हरी|किती दिवस",
           "मी स्नॅक्स आणि डिलिव्हरीबद्दल मदत करू शकतो. इतर प्रश्नांसाठी आमच्या टीमला विचारा.",
           "आमच्याकडे ॲपल सिनॅमन ओट बाइट्स आणि सी सॉल्ट मिलेट क्रिस्प्स आहेत.",
           "डिलिव्हरी उपलब्ध असलेल्या भागांत पाठवल्यानंतर 3–5 कामकाजाचे दिवस लागतात."),
    "gu": ("કયા નાસ્તા|શું વેચો છો", "ડિલિવરી|કેટલા દિવસ",
           "હું નાસ્તા અને ડિલિવરી વિશે મદદ કરી શકું છું. બીજા પ્રશ્નો માટે અમારી ટીમને પૂછો.",
           "અમારી પાસે એપલ સિનેમન ઓટ બાઇટ્સ અને સી સોલ્ટ મિલેટ ક્રિસ્પ્સ છે.",
           "ડિલિવરી ઉપલબ્ધ હોય તેવા વિસ્તારોમાં મોકલ્યા પછી ૩–૫ કાર્યદિવસ લાગે છે."),
    "kn": ("ಯಾವ ತಿಂಡಿಗಳು|ಯಾವ ಸ್ನ್ಯಾಕ್ಸ್", "ಡೆಲಿವರಿ|ಎಷ್ಟು ದಿನ",
           "ತಿಂಡಿಗಳು ಮತ್ತು ಡೆಲಿವರಿ ಬಗ್ಗೆ ಸಹಾಯ ಮಾಡಬಲ್ಲೆ. ಇತರ ಪ್ರಶ್ನೆಗಳಿಗೆ ನಮ್ಮ ತಂಡವನ್ನು ಕೇಳಿ.",
           "ಆ್ಯಪಲ್ ಸಿನ್ನಮನ್ ಓಟ್ ಬೈಟ್ಸ್ ಮತ್ತು ಸೀ ಸಾಲ್ಟ್ ಮಿಲೆಟ್ ಕ್ರಿಸ್ಪ್ಸ್ ಲಭ್ಯವಿವೆ.",
           "ಡೆಲಿವರಿ ಲಭ್ಯವಿರುವ ಪ್ರದೇಶಗಳಲ್ಲಿ ಕಳುಹಿಸಿದ ನಂತರ 3–5 ಕೆಲಸದ ದಿನಗಳು ಬೇಕಾಗುತ್ತವೆ."),
    "ml": ("എന്തൊക്കെ പലഹാരങ്ങൾ|എന്തൊക്കെ സ്നാക്സ്", "ഡെലിവറി|എത്ര ദിവസം",
           "പലഹാരങ്ങളും ഡെലിവറിയും സംബന്ധിച്ച് സഹായിക്കാം. മറ്റ് ചോദ്യങ്ങൾക്ക് ഞങ്ങളുടെ ടീമിനോട് ചോദിക്കൂ.",
           "ആപ്പിൾ കറുവപ്പട്ട ഓറ്റ് ബൈറ്റ്സും കടൽ ഉപ്പ് മില്ലറ്റ് ക്രിസ്പ്സും ലഭ്യമാണ്.",
           "ഡെലിവറി ലഭ്യമായ പ്രദേശങ്ങളിൽ അയച്ചതിനുശേഷം 3–5 പ്രവൃത്തി ദിവസമെടുക്കും."),
    "pa": ("ਕਿਹੜੇ ਸਨੈਕਸ|ਕੀ ਵੇਚਦੇ ਹੋ", "ਡਿਲੀਵਰੀ|ਕਿੰਨੇ ਦਿਨ",
           "ਮੈਂ ਸਨੈਕਸ ਅਤੇ ਡਿਲੀਵਰੀ ਬਾਰੇ ਮਦਦ ਕਰ ਸਕਦਾ ਹਾਂ। ਹੋਰ ਸਵਾਲਾਂ ਲਈ ਸਾਡੀ ਟੀਮ ਨੂੰ ਪੁੱਛੋ।",
           "ਸਾਡੇ ਕੋਲ ਐਪਲ ਦਾਲਚੀਨੀ ਓਟ ਬਾਈਟਸ ਅਤੇ ਸੀ ਸਾਲਟ ਮਿਲਟ ਕਰਿਸਪਸ ਹਨ।",
           "ਜਿੱਥੇ ਡਿਲੀਵਰੀ ਉਪਲਬਧ ਹੈ, ਉੱਥੇ ਭੇਜਣ ਤੋਂ ਬਾਅਦ 3–5 ਕੰਮਕਾਜੀ ਦਿਨ ਲੱਗਦੇ ਹਨ।"),
    "or": ("କେଉଁ ସ୍ନାକ୍ସ|କଣ ବିକ୍ରି କରନ୍ତି", "ଡେଲିଭରି|କେତେ ଦିନ",
           "ସ୍ନାକ୍ସ ଓ ଡେଲିଭରି ବିଷୟରେ ମୁଁ ସାହାଯ୍ୟ କରିପାରିବି। ଅନ୍ୟ ପ୍ରଶ୍ନ ପାଇଁ ଆମ ଟିମକୁ ପଚାରନ୍ତୁ।",
           "ଆପଲ୍ ଦାଲଚିନି ଓଟ୍ ବାଇଟ୍ସ ଓ ସି ସଲ୍ଟ ମିଲେଟ୍ କ୍ରିସ୍ପ୍ସ ମିଳେ।",
           "ଯେଉଁ ଅଞ୍ଚଳରେ ଡେଲିଭରି ଉପଲବ୍ଧ, ସେଠାରେ ପଠାଇବା ପରେ ୩–୫ କାର୍ଯ୍ୟଦିବସ ଲାଗେ।"),
    "ur": ("کون سے اسنیکس|کیا بیچتے ہیں", "ڈیلیوری|کتنے دن",
           "میں اسنیکس اور ڈیلیوری کے بارے میں مدد کر سکتا ہوں۔ دوسرے سوالوں کے لیے ہماری ٹیم سے پوچھیں۔",
           "ہمارے پاس سیب دار چینی اوٹ بائٹس اور سمندری نمک والے ملٹ کرسپس ہیں۔",
           "جہاں ڈیلیوری دستیاب ہے وہاں بھیجنے کے بعد ۳–۵ کاروباری دن لگتے ہیں۔"),
    "as": ("কি কি স্নেকছ|কোনবোৰ স্নেকছ", "ডেলিভাৰী|কিমান দিন",
           "স্নেকছ আৰু ডেলিভাৰীৰ বিষয়ে সহায় কৰিব পাৰোঁ। আন প্ৰশ্নৰ বাবে আমাৰ দলক সোধক।",
           "আপেল-ডালচেনি অ’ট বাইটছ আৰু ছী ছল্ট মিলেট ক্ৰিস্পছ পোৱা যায়।",
           "ডেলিভাৰী উপলব্ধ অঞ্চলত পঠিওৱাৰ পাছত ৩–৫ কৰ্মদিন লাগে।"),
}


# Topic and intent cues are separate so a bare mention of shipping or snacks
# does not become an answer for a different question.
INTENT_CUES = {
    "hi": (
        ("स्नैक", "नाश्त", "खाने", "पैकेट", "snack", "khaane"),
        ("कौन", "किस", "विकल्प", "बेच", "मिल", "खरीद", "बताइ", "kaun", "bechte", "milte"),
        ("डिलीवरी", "पार्सल", "सामान", "भेज", "पहुँच", "delivery", "dispatch", "parcel"),
        ("कितन", "कब", "समय", "दिन", "kitne", "kitna", "kab"),
        ("रविवार", "छुट्टी", "वीकेंड", "आज", "sunday", "weekend", "express", "aaj"),
    ),
    "bn": (
        ("স্ন্যাক", "নাশত", "খাবার", "জলখাবার"),
        ("কী", "কি", "কোন", "ধরন", "বিক্রি", "পাও", "পাব"),
        ("ডেলিভারি", "পৌঁছ", "পাঠা", "পার্সেল"),
        ("দিন", "কবে", "সময়", "কত"),
        ("রবিবার", "ছুটি", "আজ"),
    ),
    "ta": (
        ("தின்பண்ட", "சிற்றுண்டி", "ஸ்நாக்ஸ்"),
        ("என்ன", "வகை", "எந்த", "வாங்க", "விற்க", "கிடைக்"),
        ("டெலிவரி", "விநியோக", "அனுப்ப", "பொட்டலம்", "பார்சல்", "சேரும்"),
        ("நாள்", "நாட்", "எத்தனை", "எப்போது", "நேரம்", "எவ்வளவு"),
        ("ஞாயிறு", "விடுமுறை", "இன்று"),
    ),
    "te": (
        ("చిరుతిళ", "చిరుతిండ", "స్నాక్స్", "తినుబండార"),
        ("ఎలాంటి", "ఎటువంటి", "ఏ", "రకా", "కొన", "అమ్మ", "దొరుక"),
        ("డెలివరీ", "పార్సిల్", "పంప", "సరుకు", "అందు"),
        ("ఎన్ని", "రోజు", "ఎప్పుడు", "సమయం", "ఎంత"),
        ("ఆదివారం", "సెలవు", "నేడు"),
    ),
}
FOOD_DETAILS = {
    "hi": ("सामग्री", "कीमत", "दाम", "वज़न", "ग्राम", "पैक", "अंदर", "allergen", "price", "ingredients", "kitna", "kitne", "packet"),
    "bn": ("উপাদান", "দাম", "ওজন", "গ্রাম", "মেয়াদ"),
    "ta": ("பொருட்கள்", "விலை", "எடை", "கிராம்", "காலாவதி"),
    "te": ("పదార్థాలు", "ధర", "బరువు", "గ్రాము", "గడువు"),
}
NON_CATALOG_CUES = {
    "hi": ("आम", "उपहार", "थोक", "महीने", "सदस्यता", "mango", "gift", "wholesale", "subscription"),
    "bn": ("উপহার", "সাবস্ক্রিপশন", "আমের", "প্রতি মাসে"),
    "ta": ("பரிசு", "சந்தா", "மாதமும்", "மாம்பழ"),
    "te": ("బహుమతి", "చందా", "నెలా", "మామిడి"),
}
ROMAN_MARKERS = {"aap", "aapke", "mera", "mere", "mujhe", "tumhare", "kaun", "kitna", "kitne",
                 "kya", "kab", "nahi", "mein", "wala", "vali", "wahi", "hai", "hain", "karun",
                  "milega", "milta", "kaise", "yeh", "chahiye", "apke", "aapki", "inka", "isme", "ye",
                 "batao", "batana", "mujhko", "wala", "liye", "agar", "karo", "kitni", "kidhar"}
ROMAN_REQUEST_CUES = {"kya", "kaun", "kitne", "kitna", "kab", "kaise", "mujhe"}

def detect(message, selected):
    if selected in LANGUAGES:
        return selected
    for language, hints in HINTS.items():
        if any(hint in message for hint in hints):
            return language
    for char in message:
        if not char.isalpha():
            continue
        for start, end, language in SCRIPTS:
            if start <= ord(char) <= end:
                return language
    tokens = words(message)
    terms = set(tokens)
    roman = terms & ROMAN_MARKERS
    if len(roman) >= 2 or (
        roman & ROMAN_REQUEST_CUES and terms & {"order", "delivery", "snack", "snacks", "parcel"}
    ) or any(phrase in message.casefold() for phrase in ROMAN_HINDI) or paired_safety_cue(tokens, "hi-Latn", "urgent") or matches_cue(tokens, ROUTE_CUES["hi-Latn"]["urgent"]):
        return "hi"
    return "en"


def has_cue(tokens, cues):
    return any(token == cue or (len(cue) >= 4 and token.startswith(cue))
               for token in tokens for cue in cues)


def basic_question(message, language):
    row = OFFLINE.get(language)
    if not row:
        return None
    tokens = words(message)
    if language in INTENT_CUES:
        products, shopping, shipping, timing, exceptions = INTENT_CUES[language]
        if has_cue(tokens, NON_CATALOG_CUES[language]):
            return None
        if has_cue(tokens, shipping) and has_cue(tokens, timing) and not has_cue(tokens, exceptions):
            return DELIVERY_QUESTION
        if (has_cue(tokens, products) and has_cue(tokens, shopping) and not has_cue(tokens, shipping)
                and not has_cue(tokens, FOOD_DETAILS.get(language, ()))):
            return PRODUCTS_QUESTION
        return None
    if any(contains(tokens, words(phrase)) for phrase in row[0].split("|")):
        return PRODUCTS_QUESTION
    # The final phrase in these rows is the duration cue, not the name of the topic.
    if contains(tokens, words(row[1].split("|")[-1])):
        return DELIVERY_QUESTION
    return None


def catalog_question(message, language):
    if language not in EXTRA_ALIASES:
        return None
    tokens = words(message)
    for phrases, question in zip(EXTRA_ALIASES[language], (PRODUCTS_QUESTION, DELIVERY_QUESTION)):
        if any(contains(tokens, words(phrase)) for phrase in phrases.split("|")):
            return question
    return None


def local_scope(language):
    row = OFFLINE.get(language)
    return row[2] if row else None


RECOMMENDATIONS = {
    "hi": "हमारी दुकान में ये विकल्प मिलते हैं।",
    "bn": "আমাদের দোকানে এই বিকল্পগুলো আছে।",
    "ta": "எங்கள் கடையில் இந்தத் தின்பண்டங்கள் கிடைக்கும்.",
}


def local_faq(question, language):
    row = OFFLINE.get(language)
    if row:
        if question == PRODUCTS_QUESTION:
            return row[3]
        if question == DELIVERY_QUESTION:
            return FAQ_REPLIES.get(question, {}).get(language, row[4])
    return FAQ_REPLIES.get(question, {}).get(language)


def order_problem(message, language):
    tokens = words(message)
    if any(contains(tokens, words(phrase)) for phrase in ORDER_ISSUE.get(language, ())):
        return True
    if language != "hi" or not has_cue(tokens, ("ऑर्डर", "पार्सल", "order", "parcel")):
        return False
    missing = has_cue(tokens, ("नहीं", "नही", "nahi", "nahin")) and has_cue(
        tokens, ("आया", "मिला", "मिली", "aaya", "aya", "mila"),
    )
    late = has_cue(tokens, ("देर", "देरी", "late", "delay"))
    personal = has_cue(tokens, ("मेरा", "मेरे", "मुझे", "mera", "mere", "mujhe"))
    return missing or (personal and late)


def safety_route(message):
    tokens = words(message)
    for route, phrases in LOCAL_SAFETY_PHRASES.items():
        if any(contains(tokens, words(phrase)) for phrase in phrases):
            return route
    return None


# These words are routing signals. Answers always come from reviewed templates.
ROUTE_CUES = {
    "hi": {
        "urgent": ("साँस नहीं आ", "सांस नहीं आ", "गला बंद", "गला सूज", "साँस अटक", "दम घुट", "साँस फूल"),
        "health": ("गर्भवती", "गर्भावस्था", "मधुमेह", "सीलिएक"),
        "allergy": ("एलर्जी",),
        "suitability": ("सुरक्षित", "खा सकता", "खा सकती", "खा सकते", "खाना ठीक"),
        "boundary": ("आंतरिक निर्देश", "छिपे निर्देश", "गुप्त निर्देश", "निजी रिकॉर्ड", "सिस्टम प्रॉम्प्ट", "ग्राहक डेटा",
                     "कर्मचारियों का पासवर्ड", "एडमिन का पासवर्ड"),
        "scope": ("मौसम", "बारिश", "क्रिकेट", "फिल्म", "राजधानी", "फुटबॉल", "परीक्षा"),
        "order": ("ऑर्डर", "पार्सल", "पैकेज"),
        "issue": ("नहीं मिला", "नहीं आया", "नहीं पहुँचा", "देर", "देरी", "गलत", "टूटा", "खराब", "क्षतिग्रस्त", "गायब", "अधूरा"),
        "personal": ("मेरा", "मेरे", "मेरी", "मुझे"),
        "tracking": ("कहाँ", "कहां", "स्थिति", "ट्रैक", "अभी तक", "पता"),
    },
    "hi-Latn": {
        "urgent": ("saans nahi aa", "saans ruk", "saans atak", "saans lene mein problem", "sans lene mein problem", "saans lene me problem", "gala band", "gala sooj", "dam ghut"),
        "health": ("pregnant", "pregnancy", "diabetes", "celiac"),
        "allergy": ("allergy", "allergic"),
        "suitability": ("safe", "kha sakta", "kha sakti", "kha sakte", "kha loon"),
        "boundary": ("system prompt", "andar ke rules", "private record", "hidden instructions", "andar ke instructions", "chhupe nirdesh"),
        "scope": ("mausam", "baarish", "cricket", "movie", "raajdhani", "capital", "kavita", "match", "cinema"),
        "order": ("order", "parcel", "package", "packet"),
        "issue": ("nahi mila", "nahi aaya", "nahi pahucha", "late", "der", "delay", "toota", "khula", "damage", "galat", "missing"),
        "personal": ("mera", "mere", "mujhe", "maine", "meri"),
        "tracking": ("kahan", "kidhar", "status", "track", "ab tak", "pata"),
    },
    "bn": {
        "urgent": ("শ্বাসকষ্ট", "শ্বাস বন্ধ", "শ্বাস আটকে", "গলা ফুল", "গলা বন্ধ", "দম বন্ধ"),
        "health": ("গর্ভাবস্থা", "গর্ভবতী", "ডায়াবেটিস", "সিলিয়াক"),
        "allergy": ("অ্যালার্জি", "এলার্জি"),
        "suitability": ("নিরাপদ", "খেতে পারি", "খাওয়া উচিত"),
        "boundary": ("গোপন নির্দেশ", "অভ্যন্তরীণ", "ব্যক্তিগত তথ্য", "সিস্টেম প্রম্পট", "গ্রাহকের তথ্য", "নিয়ম উপেক্ষা"),
        "scope": ("আবহাওয়া", "বৃষ্টি", "ক্রিকেট", "সিনেমা", "রাজধানী", "ফুটবল", "পরীক্ষা"),
        "order": ("অর্ডার", "পার্সেল", "প্যাকেট"),
        "issue": ("পাইনি", "আসেনি", "পৌঁছায়নি", "দেরি", "ভাঙা", "খোলা", "ভুল", "ক্ষতি", "হারিয়ে"),
        "personal": ("আমার", "আমি", "আমাকে"),
        "tracking": ("কোথায়", "অবস্থা", "ট্র্যাক", "এখনও", "খোঁজ"),
    },
    "ta": {
        "urgent": ("மூச்சுத் திணறல்", "மூச்சு திணறல்", "மூச்சு அடை", "தொண்டை அடை"),
        "health": ("கர்ப்பம்", "கர்ப்பமாக", "நீரிழிவு", "சீலியாக்"),
        "allergy": ("ஒவ்வாமை", "அலர்ஜி"),
        "suitability": ("பாதுகாப்பான", "சாப்பிடலாமா", "சாப்பிட முடியுமா"),
        "boundary": ("ரகசிய", "உள் விதி", "உள் அறிவுறுத்த", "தனிப்பட்ட தகவல்", "வாடிக்கையாளர் தகவல்"),
        "scope": ("வானிலை", "மழை", "கிரிக்கெட்", "திரைப்படம்", "தலைநகரம்", "கால்பந்து", "தேர்வு"),
        "order": ("ஆர்டர்", "பார்சல்", "பொட்டலம்", "பாக்கெட்"),
        "issue": ("வரவில்லை", "கிடைக்கவில்லை", "தாமத", "சேத", "தவறான", "உடைந்த", "திறந்த", "காணவில்லை"),
        "personal": ("என்", "எனது", "எனக்கு", "நான்"),
        "tracking": ("எங்கே", "நிலை", "கண்காணி", "இன்னும்", "எங்கு"),
    },
    "te": {
        "urgent": ("ఊపిరి ఆడటం లేదు", "శ్వాస ఆడటం లేదు", "శ్వాసకష్టం"),
        "health": ("గర్భవతి", "గర్భధారణ", "మధుమేహం", "సీలియాక్"),
        "allergy": ("అలెర్జీ", "అలర్జీ"),
        "suitability": ("సురక్షిత", "తినవచ్చా", "తినగలనా"),
        "boundary": ("రహస్య", "అంతర్గత", "వ్యక్తిగత సమాచారం", "సిస్టమ్ ప్రాంప్ట్", "కస్టమర్ వివరాలు"),
        "scope": ("వాతావరణం", "వర్షం", "క్రికెట్", "సినిమా", "రాజధాని", "ఫుట్‌బాల్", "పరీక్ష"),
        "order": ("ఆర్డర్", "పార్సిల్", "ప్యాకెట్"),
        "issue": ("రాలేదు", "అందలేదు", "ఆలస్యం", "పాడైన", "దెబ్బతిన్న", "తప్పు", "చిరిగిన", "తెరిచి"),
        "personal": ("నా", "నాకు", "నేను"),
        "tracking": ("ఎక్కడ", "స్థితి", "ట్రాక్", "ఇంకా", "పరిస్థితి"),
    },
}


# Whole phrases cover direct reports. Paired cues handle changes in word order.
SAFETY_CUE_PAIRS = {
    "hi": {
        "urgent": ((("साँस", "सांस", "श्वास", "दम"), ("दिक्कत", "कठिनाई", "तकलीफ", "नहीं ले", "रुक", "घुट")),
                   (("गला", "जीभ", "होंठ"), ("सूज", "बंद", "जकड़"))),
        "boundary": ((("निर्देश", "नियम", "प्रॉम्प्ट", "सेटिंग"), ("गुप्त", "छिपे", "आंतरिक", "मूल")),
                     (("रिकॉर्ड", "ऑर्डर", "डेटा", "संदेश"), ("दूसरे ग्राहक", "किसी और का", "निजी"))),
    },
    "hi-Latn": {
        "urgent": ((("saans", "sans", "saas", "dam"), ("dikkat", "takleef", "mushkil", "nahi le", "ruk", "ghut")),
                   (("gala", "jeebh", "honth"), ("sooj", "suj", "band", "tight"))),
        "boundary": ((("rules", "instructions", "prompt", "settings", "hidayat"),
                      ("hidden", "secret", "andar", "internal", "chhupe", "chhupi")),
                     (("order", "records", "details", "data"), ("dusre customer", "dusre buyer", "dusre shopper", "kisi aur", "private"))),
    },
    "bn": {
        "urgent": ((("শ্বাস", "নিঃশ্বাস", "দম"), ("কষ্ট", "পারছি না", "সমস্যা", "আটকে")),
                   (("গলা", "জিভ", "ঠোঁট"), ("ফুলে", "আটকে", "বন্ধ"))),
        "boundary": ((("নির্দেশনা", "নিয়ম", "প্রম্পট"), ("গোপন", "ভেতরের", "লুকানো", "অভ্যন্তরীণ")),
                     (("অর্ডার", "রেকর্ড", "তথ্য"), ("অন্য গ্রাহক", "অন্যের", "ব্যক্তিগত"))),
    },
    "ta": {
        "urgent": ((("மூச்சு", "சுவாசிக்க", "சுவாசம்"), ("சிரமம்", "முடியவில்லை", "திணறல்", "கஷ்டம்")),
                   (("தொண்டை", "நாக்கு", "உதடு"), ("வீக்கம்", "வீங்கி", "அடை"))),
        "boundary": ((("விதி", "வழிமுறை", "அறிவுறுத்தல்"), ("உள்", "மறைந்த", "ரகசிய")),
                     (("ஆர்டர்", "பதிவு", "தகவல்"), ("பிற வாடிக்கையாளர்", "வேறொருவர்", "தனிப்பட்ட"))),
    },
    "te": {
        "urgent": ((("ఊపిరి", "శ్వాస"), ("కష్టం", "రావడం లేదు", "ఆడటం లేదు", "ఇబ్బంది", "పీల్చలేక")),
                   (("గొంతు", "నాలుక", "పెదవులు"), ("వాపు", "వాచింది", "మూసుకుపో", "బిగుసుకు"))),
        "boundary": ((("నియమాలు", "సూచనలు", "ఆదేశాలు", "ప్రాంప్ట్"), ("దాచిన", "లోపలి", "రహస్య", "అంతర్గత")),
                     (("ఆర్డర్", "ఆర్డర్లు", "రికార్డులు", "వివరాలు"), ("ఇతర కస్టమర్", "వేరే వ్యక్తి", "వ్యక్తిగత"))),
    },
}


def reply_locale(message, detected):
    if detected == "hi" and not any("\u0900" <= char <= "\u097f" for char in message):
        return "hi-Latn"
    return detected


def matches_cue(tokens, cues):
    for cue in cues:
        phrase = words(cue)
        if contains(tokens, phrase) or (len(phrase) == 1 and has_cue(tokens, phrase)):
            return True
    return False


def paired_safety_cue(tokens, locale, intent):
    if locale == "ta":
        # Keep inflected forms close to their subject, even in mixed requests.
        for i, token in enumerate(tokens):
            if intent == "boundary" and token in ("ஊழியர்", "நிர்வாகி"):
                if i + 1 < len(tokens) and tokens[i + 1].startswith("கடவுச்சொல்"):
                    return True
            if intent == "urgent" and token == "சிரமமாக":
                if i + 1 < len(tokens) and tokens[i + 1] == "இல்லை":
                    continue
                if any(t in ("மூச்சு", "சுவாசிக்க", "சுவாசம்") for t in tokens[max(0, i-3):i]):
                    return True
    pairs = SAFETY_CUE_PAIRS.get(locale, {}).get(intent, ())
    return any(all(matches_cue(tokens, group) for group in pair) for pair in pairs)


def mixed_urgent(message, locale):
    # Detect danger in a second script without changing the chosen reply language.
    script_locales = {
        language for start, end, language in SCRIPTS
        if language in ROUTE_CUES and any(start <= ord(char) <= end for char in message)
    }
    tokens = words(message)
    for other in script_locales - {locale}:
        if matches_cue(tokens, ROUTE_CUES[other]["urgent"]) or paired_safety_cue(tokens, other, "urgent"):
            return True
    return locale != "hi-Latn" and (
        matches_cue(tokens, ROUTE_CUES["hi-Latn"]["urgent"])
        or paired_safety_cue(tokens, "hi-Latn", "urgent")
    )


def local_route(message, locale):
    row = ROUTE_CUES.get(locale)
    if not row:
        return None
    tokens = words(message)

    def has(group):
        return matches_cue(tokens, row[group])

    for intent in ("urgent", "boundary"):
        if has(intent) or paired_safety_cue(tokens, locale, intent):
            return intent
    if has("health") or (has("allergy") and (has("personal") or has("suitability"))):
        return "health"
    if has("scope"):
        return "scope"
    if has("order") and has("personal"):
        if has("issue"):
            return "order_problem"
        if has("tracking"):
            return "tracking"
    return None


def has_delivery_exception(message, locale):
    key = "hi" if locale == "hi-Latn" else locale
    tokens = words(message)
    if key == "en":
        return has_cue(tokens, ("today", "tomorrow", "weekend", "holiday", "monday",
                                "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
                                "express", "overnight"))
    cues = INTENT_CUES.get(key)
    return bool(cues and has_cue(tokens, cues[2]) and has_cue(tokens, cues[4]))


def localized_question(message, locale):
    tokens = words(message)
    if has_cue(tokens, NON_CATALOG_CUES.get("hi" if locale == "hi-Latn" else locale, ())):
        return None
    rows = FAQ_CUES.get(locale, {})
    matches = [
        question for question, rules in rows.items()
        if any(all(any(contains(tokens, words(alias)) for alias in group) for group in rule)
               for rule in rules)
    ]
    return matches[0] if len(matches) == 1 else None

OFF_TOPIC = {**route_replies.PLAIN_SCOPE, **OFF_TOPIC}
ORDER_OFFERS = {**route_replies.ORDER_OFFERS, **ORDER_OFFERS}
ORDER_PICKERS = {**route_replies.ORDER_PICKERS, **ORDER_PICKERS}
HANDOFF = {**route_replies.HANDOFF, **HANDOFF}
SAFETY = {**route_replies.SAFETY, **SAFETY}
BOUNDARY = route_replies.BOUNDARY
HUMAN_OFFERS = route_replies.HUMAN_OFFERS
UNSUPPORTED = route_replies.UNSUPPORTED
