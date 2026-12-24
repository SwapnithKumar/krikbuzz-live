export type LanguageCode = "en" | "hi" | "te" | "ta" | "kn";

export interface LanguageOption {
  code: LanguageCode;
  nativeLabel: string;
  shortLabel: string;
}

export const LANGUAGES: LanguageOption[] = [
  { code: "en", nativeLabel: "English", shortLabel: "EN" },
  { code: "hi", nativeLabel: "हिन्दी", shortLabel: "हिं" },
  { code: "te", nativeLabel: "తెలుగు", shortLabel: "తె" },
  { code: "ta", nativeLabel: "தமிழ்", shortLabel: "த" },
  { code: "kn", nativeLabel: "ಕನ್ನಡ", shortLabel: "ಕ" },
];

export interface TranslationStrings {
  tagline: string;
  signIn: string;
  logOut: string;
  live: string;
  paused: string;
  upcoming: string;
  completed: string;
  reconnecting: string;
  offline: string;
  connecting: string;
  wicketAlerts: string;
  alertsOn: string;
  bowlBall: string;
  bowling: string;
  toss: string;
  electedTo: string;
  target: string;
  need: string;
  runs: string;
  onStrike: string;
  bowler: string;
  recent: string;
  prevOver: string;
  tabCommentary: string;
  tabScorecard: string;
  tabSquads: string;
  tabPredict: string;
  tabAsk: string;
  tabChat: string;
  ballByBall: string;
  deliveries: string;
  noDeliveries: string;
  predictOver: string;
  yourPoints: string;
  exactHits: string;
  submitPrediction: string;
  signInToPredict: string;
  leaderboard: string;
  fans: string;
  noPredictions: string;
  fanChat: string;
  aiModerated: string;
  chatPlaceholder: string;
  chatPlaceholderSignedOut: string;
  askMatch: string;

  askPlaceholder: string;
  askPlaceholderSignedOut: string;
  askHint: string;
  checkingStats: string;
  dataUnavailable: string;

  batting: string;
  bowlingTable: string;
  extras: string;
  fallOfWickets: string;
  noScorecard: string;
}

export const TRANSLATIONS: Record<LanguageCode, TranslationStrings> = {
  en: {
    tagline: "Real-Time Cricket Match Centre · AI Powered",
    signIn: "Sign In",
    logOut: "Log out",
    live: "LIVE",
    paused: "Paused",
    upcoming: "UPCOMING",
    completed: "FINAL",
    reconnecting: "RECONNECTING",
    offline: "OFFLINE",
    connecting: "CONNECTING",
    wicketAlerts: "Alerts",
    alertsOn: "Alerts On",
    bowlBall: "Bowl Ball",
    bowling: "Bowling…",
    toss: "Toss",
    electedTo: "elected to",
    target: "Target",
    need: "Need",
    runs: "runs",
    onStrike: "Crease",
    bowler: "Bowler",
    recent: "Recent",
    prevOver: "Prev Over",
    tabCommentary: "Commentary",
    tabScorecard: "Scorecard",
    tabSquads: "Squads",
    tabPredict: "Predict & Rank",
    tabAsk: "Ask AI",
    tabChat: "Fan Chat",
    ballByBall: "Ball-by-Ball",
    deliveries: "deliveries",
    noDeliveries: "No deliveries yet. Waiting for the first ball…",
    predictOver: "Predict Over",
    yourPoints: "Points",
    exactHits: "Exact Hits",
    submitPrediction: "Lock Prediction",
    signInToPredict: "Sign in to Predict",
    leaderboard: "Leaderboard",
    fans: "fans",
    noPredictions: "No scored predictions yet. Predict the next over to claim #1!",
    fanChat: "Fan Chat",
    aiModerated: "AI Moderated",
    chatPlaceholder: "Join the conversation… (5 / 10s)",
    chatPlaceholderSignedOut: "Sign in to chat…",
    askMatch: "Ask the Match",

    askPlaceholder: "Ask anything about any match…",
    askPlaceholderSignedOut: "Sign in to ask AI…",
    askHint: "Ask about scores, players or a specific over.",
    checkingStats: "Checking the scorecard…",
    dataUnavailable:
      "I couldn’t find that in the match stats. Try asking about a player or an over.",

    batting: "Batting",
    bowlingTable: "Bowling",
    extras: "Extras",
    fallOfWickets: "Fall of Wickets",
    noScorecard: "Scorecard will populate once the first ball is bowled.",
  },
  hi: {
    tagline: "रीयल-टाइम क्रिकेट मैच सेंटर · AI द्वारा संचालित",
    signIn: "साइन इन",
    logOut: "लॉग आउट",
    live: "लाइव",
    paused: "विराम",
    upcoming: "आगामी",
    completed: "समाप्त",
    reconnecting: "पुनः जुड़ रहा है",
    offline: "ऑफ़लाइन",
    connecting: "जुड़ रहा है",
    wicketAlerts: "अलर्ट",
    alertsOn: "अलर्ट चालू",
    bowlBall: "गेंद डालें",
    bowling: "गेंदबाज़ी…",
    toss: "टॉस",
    electedTo: "ने चुना",
    target: "लक्ष्य",
    need: "चाहिए",
    runs: "रन",
    onStrike: "क्रीज़ पर",
    bowler: "गेंदबाज़",
    recent: "हाल ही में",
    prevOver: "पिछला ओवर",
    tabCommentary: "कमेंट्री",
    tabScorecard: "स्कोरकार्ड",
    tabSquads: "टीम",
    tabPredict: "भविष्यवाणी",
    tabAsk: "AI से पूछें",
    tabChat: "फ़ैन चैट",
    ballByBall: "गेंद-दर-गेंद",
    deliveries: "गेंदें",
    noDeliveries: "अभी तक कोई गेंद नहीं फेंकी गई…",
    predictOver: "ओवर भविष्यवाणी",
    yourPoints: "अंक",
    exactHits: "सटीक",
    submitPrediction: "भविष्यवाणी लॉक करें",
    signInToPredict: "भविष्यवाणी के लिए साइन इन करें",
    leaderboard: "लीडरबोर्ड",
    fans: "फ़ैन्स",
    noPredictions: "अभी तक कोई स्कोर की गई भविष्यवाणी नहीं।",
    fanChat: "फ़ैन चैट",
    aiModerated: "AI मॉडरेटेड",
    chatPlaceholder: "अपनी प्रतिक्रिया लिखें… (5 / 10s)",
    chatPlaceholderSignedOut: "चैट के लिए साइन इन करें…",
    askMatch: "मैच से पूछें",

    askPlaceholder: "किसी भी मैच के बारे में कुछ भी पूछें…",
    askPlaceholderSignedOut: "AI से पूछने के लिए साइन इन करें…",
    askHint: "स्कोर, खिलाड़ियों या किसी ओवर के बारे में पूछें।",
    checkingStats: "स्कोरकार्ड देख रहे हैं…",
    dataUnavailable: "मैच के आँकड़ों में यह जानकारी नहीं मिली।",

    batting: "बल्लेबाज़ी",
    bowlingTable: "गेंदबाज़ी",
    extras: "अतिरिक्त",
    fallOfWickets: "विकेट पतन",
    noScorecard: "पहली गेंद के बाद स्कोरकार्ड दिखेगा।",
  },
  te: {
    tagline: "రియల్-టైమ్ క్రికెట్ మ్యాచ్ సెంటర్ · AI ఆధారితం",
    signIn: "సైన్ ఇన్",
    logOut: "లాగ్ అవుట్",
    live: "లైవ్",
    paused: "విరామం",
    upcoming: "రాబోయే",
    completed: "ముగిసింది",
    reconnecting: "మళ్లీ కనెక్ట్ అవుతోంది",
    offline: "ఆఫ్‌లైన్",
    connecting: "కనెక్ట్ అవుతోంది",
    wicketAlerts: "అలర్ట్‌లు",
    alertsOn: "అలర్ట్ ఆన్",
    bowlBall: "బాల్ వేయండి",
    bowling: "బౌలింగ్…",
    toss: "టాస్",
    electedTo: "ఎంచుకుంది",
    target: "లక్ష్యం",
    need: "అవసరం",
    runs: "పరుగులు",
    onStrike: "క్రీజ్‌లో",
    bowler: "బౌలర్",
    recent: "ఇటీవలి",
    prevOver: "గత ఓవర్",
    tabCommentary: "కామెంట్రీ",
    tabScorecard: "స్కోర్‌కార్డ్",
    tabSquads: "జట్లు",
    tabPredict: "అంచనా",
    tabAsk: "AI ను అడగండి",
    tabChat: "ఫ్యాన్ చాట్",
    ballByBall: "బాల్-బై-బాల్",
    deliveries: "బంతులు",
    noDeliveries: "ఇంకా బంతులు వేయబడలేదు…",
    predictOver: "ఓవర్ అంచనా",
    yourPoints: "పాయింట్లు",
    exactHits: "సరైనవి",
    submitPrediction: "అంచనా లాక్ చేయండి",
    signInToPredict: "అంచనాకు సైన్ ఇన్ చేయండి",
    leaderboard: "లీడర్‌బోర్డ్",
    fans: "అభిమానులు",
    noPredictions: "ఇంకా స్కోర్ చేసిన అంచనాలు లేవు.",
    fanChat: "ఫ్యాన్ చాట్",
    aiModerated: "AI మోడరేషన్",
    chatPlaceholder: "మీ స్పందన రాయండి… (5 / 10s)",
    chatPlaceholderSignedOut: "చాట్ కోసం సైన్ ఇన్ చేయండి…",
    askMatch: "మ్యాచ్‌ను అడగండి",

    askPlaceholder: "ఏ మ్యాచ్ గురించి అయినా అడగండి…",
    askPlaceholderSignedOut: "AI ని అడగడానికి సైన్ ఇన్ చేయండి…",
    askHint: "స్కోరు, ఆటగాళ్లు లేదా ఓవర్ గురించి అడగండి.",
    checkingStats: "స్కోర్‌కార్డ్ చూస్తున్నాం…",
    dataUnavailable: "మ్యాచ్ గణాంకాల్లో ఈ సమాచారం దొరకలేదు.",

    batting: "బ్యాటింగ్",
    bowlingTable: "బౌలింగ్",
    extras: "ఎక్స్‌ట్రాలు",
    fallOfWickets: "వికెట్ల పతనం",
    noScorecard: "మొదటి బాల్ తర్వాత స్కోర్‌కార్డ్ వస్తుంది.",
  },
  ta: {
    tagline: "நேரலை கிரிக்கெட் மையம் · AI திறன் கொண்டது",
    signIn: "உள்நுழை",
    logOut: "வெளியேறு",
    live: "நேரலை",
    paused: "இடைவேளை",
    upcoming: "வரவிருக்கும்",
    completed: "முடிந்தது",
    reconnecting: "மீண்டும் இணைக்கிறது",
    offline: "ஆஃப்லைன்",
    connecting: "இணைக்கிறது",
    wicketAlerts: "அலர்ட்",
    alertsOn: "அலர்ட் ஆன்",
    bowlBall: "பந்து வீசு",
    bowling: "பந்துவீச்சு…",
    toss: "டாஸ்",
    electedTo: "தேர்ந்தெடுத்தது",
    target: "இலக்கு",
    need: "தேவை",
    runs: "ஓட்டங்கள்",
    onStrike: "களத்தில்",
    bowler: "பந்துவீச்சாளர்",
    recent: "சமீபத்திய",
    prevOver: "முந்தைய ஓவர்",
    tabCommentary: "வர்ணனை",
    tabScorecard: "ஸ்கோர்கார்டு",
    tabSquads: "அணிகள்",
    tabPredict: "கணிப்பு",
    tabAsk: "AI கேளுங்கள்",
    tabChat: "ரசிகர் அரட்டை",
    ballByBall: "பந்து-க்கு-பந்து",
    deliveries: "பந்துகள்",
    noDeliveries: "இன்னும் பந்துகள் வீசப்படவில்லை…",
    predictOver: "ஓவர் கணிப்பு",
    yourPoints: "புள்ளிகள்",
    exactHits: "சரியானவை",
    submitPrediction: "கணிப்பை பதிவு செய்",
    signInToPredict: "கணிக்க உள்நுழையவும்",
    leaderboard: "தரவரிசை",
    fans: "ரசிகர்கள்",
    noPredictions: "இன்னும் கணிப்புகள் இல்லை.",
    fanChat: "ரசிகர் அரட்டை",
    aiModerated: "AI கண்காணிப்பு",
    chatPlaceholder: "உங்கள் கருத்தை எழுதுங்கள்… (5 / 10s)",
    chatPlaceholderSignedOut: "அரட்டைக்கு உள்நுழையவும்…",
    askMatch: "போட்டியைக் கேளுங்கள்",

    askPlaceholder: "எந்த போட்டியைப் பற்றியும் கேளுங்கள்…",
    askPlaceholderSignedOut: "AI கேட்க உள்நுழையவும்…",
    askHint: "ஸ்கோர், வீரர்கள் அல்லது ஓவர் பற்றிக் கேளுங்கள்.",
    checkingStats: "ஸ்கோர்கார்டைப் பார்க்கிறோம்…",
    dataUnavailable: "போட்டி விவரங்களில் இந்தத் தகவல் கிடைக்கவில்லை.",

    batting: "பேட்டிங்",
    bowlingTable: "பந்துவீச்சு",
    extras: "எக்ஸ்ட்ரா",
    fallOfWickets: "விக்கெட் வீழ்ச்சி",
    noScorecard: "முதல் பந்துக்குப் பிறகு ஸ்கோர்கார்டு காட்டப்படும்.",
  },
  kn: {
    tagline: "ರಿಯಲ್-ಟೈಮ್ ಕ್ರಿಕೆಟ್ ಮ್ಯಾಚ್ ಸೆಂಟರ್ · AI ಶಕ್ತಿ",
    signIn: "ಸೈನ್ ಇನ್",
    logOut: "ಲಾಗ್ ಔಟ್",
    live: "ಲೈವ್",
    paused: "ವಿರಾಮ",
    upcoming: "ಮುಂಬರುವ",
    completed: "ಮುಕ್ತಾಯ",
    reconnecting: "ಮತ್ತೆ ಸಂಪರ್ಕಿಸುತ್ತಿದೆ",
    offline: "ಆಫ್‌ಲೈನ್",
    connecting: "ಸಂಪರ್ಕಿಸುತ್ತಿದೆ",
    wicketAlerts: "ಅಲರ್ಟ್",
    alertsOn: "ಅಲರ್ಟ್ ಆನ್",
    bowlBall: "ಬಾಲ್ ಎಸೆಯಿರಿ",
    bowling: "ಬೌಲಿಂಗ್…",
    toss: "ಟಾಸ್",
    electedTo: "ಆಯ್ಕೆ",
    target: "ಗುರಿ",
    need: "ಅಗತ್ಯ",
    runs: "ರನ್‌ಗಳು",
    onStrike: "ಕ್ರೀಸ್‌ನಲ್ಲಿ",
    bowler: "ಬೌಲರ್",
    recent: "ಇತ್ತೀಚಿನ",
    prevOver: "ಹಿಂದಿನ ಓವರ್",
    tabCommentary: "ವೀಕ್ಷಕ ವಿವರಣೆ",
    tabScorecard: "ಸ್ಕೋರ್‌ಕಾರ್ಡ್",
    tabSquads: "ತಂಡಗಳು",
    tabPredict: "ಊಹೆ",
    tabAsk: "AI ಕೇಳಿ",
    tabChat: "ಫ್ಯಾನ್ ಚಾಟ್",
    ballByBall: "ಬಾಲ್-ಬೈ-ಬಾಲ್",
    deliveries: "ಎಸೆತಗಳು",
    noDeliveries: "ಇನ್ನೂ ಯಾವುದೇ ಎಸೆತವಾಗಿಲ್ಲ…",
    predictOver: "ಓವರ್ ಊಹೆ",
    yourPoints: "ಅಂಕಗಳು",
    exactHits: "ನಿಖರ",
    submitPrediction: "ಊಹೆ ಲಾಕ್ ಮಾಡಿ",
    signInToPredict: "ಊಹಿಸಲು ಸೈನ್ ಇನ್ ಮಾಡಿ",
    leaderboard: "ಲೀಡರ್‌ಬೋರ್ಡ್",
    fans: "ಅಭಿಮಾನಿಗಳು",
    noPredictions: "ಇನ್ನೂ ಯಾವುದೇ ಸ್ಕೋರ್ ಮಾಡಿದ ಊಹೆಗಳಿಲ್ಲ.",
    fanChat: "ಫ್ಯಾನ್ ಚಾಟ್",
    aiModerated: "AI ನಿಯಂತ್ರಣ",
    chatPlaceholder: "ನಿಮ್ಮ ಅಭಿಪ್ರಾಯ ಬರೆಯಿರಿ… (5 / 10s)",
    chatPlaceholderSignedOut: "ಚಾಟ್ ಮಾಡಲು ಸೈನ್ ಇನ್ ಮಾಡಿ…",
    askMatch: "ಪಂದ್ಯವನ್ನು ಕೇಳಿ",

    askPlaceholder: "ಯಾವುದೇ ಪಂದ್ಯದ ಬಗ್ಗೆ ಕೇಳಿ…",
    askPlaceholderSignedOut: "AI ಕೇಳಲು ಸೈನ್ ಇನ್ ಮಾಡಿ…",
    askHint: "ಸ್ಕೋರ್, ಆಟಗಾರರು ಅಥವಾ ಓವರ್ ಬಗ್ಗೆ ಕೇಳಿ.",
    checkingStats: "ಸ್ಕೋರ್‌ಕಾರ್ಡ್ ನೋಡುತ್ತಿದ್ದೇವೆ…",
    dataUnavailable: "ಪಂದ್ಯದ ಅಂಕಿಅಂಶಗಳಲ್ಲಿ ಈ ಮಾಹಿತಿ ಸಿಗಲಿಲ್ಲ.",

    batting: "ಬ್ಯಾಟಿಂಗ್",
    bowlingTable: "ಬೌಲಿಂಗ್",
    extras: "ಎಕ್ಸ್‌ಟ್ರಾ",
    fallOfWickets: "ವಿಕೆಟ್ ಪತನ",
    noScorecard: "ಮೊದಲ ಎಸೆತದ ನಂತರ ಸ್ಕೋರ್‌ಕಾರ್ಡ್ ಕಾಣಿಸುತ್ತದೆ.",
  },
};
