/* Multi-Language UI Dictionary for OncoCircle AI (English, Hindi, Telugu, Tamil) */
window.LanApp = window.LanApp || {};

(function (ns) {
  const STORAGE_KEY = "oncocircle_lang";
  let currentLang = "en";

  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved && ["en", "hi", "te", "ta"].includes(saved)) currentLang = saved;
  } catch (_) {}

  const DICT = {
    en: {
      nav_today: "Today & Activity",
      nav_rooms: "Care Rooms",
      nav_vault: "Vault & ER",
      nav_ai: "OncoGuide AI",
      nav_admin: "Hospital Intake Desk",
      nav_clinician: "Clinician Desk",
      nav_family_home: "Family Support",
      nav_family_room: "Family Room",
      checkin_title: "1-Min Cancer Check-In",
      checkin_submit: "Complete 1-Min Check-In",
      hydration_title: "Daily Activity & Hydration",
      cycle_title: "Cycle & Immunity Watch",
      triage_title: "Triage & SOS Queue",
      meds_title: "Today's Meds & Comfort Tips",
      appts_title: "Appointments, Clinic Queue & Lab Tracking",
      bodymap_title: "Interactive 3D Body Map · Pin Pain or Tingling",
      er_card_title: "Digital ER Emergency Card",
      visit_summary_title: "28-Day Doctor Visit Summary",
      vault_reports_tab: "Reports & Brief",
      vault_rx_tab: "e-Rx & Refills",
      vault_timeline_tab: "Timeline & Discharge",
      vault_billing_tab: "Billing & Insurance",
      req_refill: "Request Refill",
      download_rx: "Print / PDF e-Rx",
      download_discharge: "Print / PDF Summary",
      req_reschedule: "Reschedule",
      book_lab: "+ Book Lab / Home Collection",
      req_appt: "+ Request Slot",
      live_queue: "Live OPD / Chemo Queue",
      no_dx_note: "Informational care tracking only — always confirm medical decisions with your oncology team.",
    },
    hi: {
      nav_today: "आज और गतिविधि",
      nav_rooms: "केयर रूम",
      nav_vault: "वॉल्ट और ER",
      nav_ai: "ऑन्कोगाइड AI",
      nav_admin: "अस्पताल प्रवेश डेस्क",
      nav_clinician: "डॉक्टर डेस्क",
      nav_family_home: "परिवार सहायता",
      nav_family_room: "फैमिली रूम",
      checkin_title: "1-मिनट कैंसर जांच",
      checkin_submit: "दैनिक जांच पूरा करें",
      hydration_title: "दैनिक गतिविधि और पानी",
      cycle_title: "कीमो चक्र और सुरक्षा",
      triage_title: "आपातकालीन अलर्ट (SOS)",
      meds_title: "आज की दवाएं और आराम सुझाव",
      appts_title: "अपॉइंटमेंट, टोकन कतार और लैब जांच",
      bodymap_title: "3D शरीर मानचित्र · दर्द या झुनझुनी चुनें",
      er_card_title: "डिजिटल ER आपातकालीन कार्ड",
      visit_summary_title: "28-दिन डॉक्टर विज़िट सारांश",
      vault_reports_tab: "रिपोर्ट और सारांश",
      vault_rx_tab: "ई-प्रिस्क्रिप्शन और रिफिल",
      vault_timeline_tab: "इलाज समयरेखा और डिस्चार्ज",
      vault_billing_tab: "बिलिंग और बीमा (Pre-Auth)",
      req_refill: "दवा रिफिल मांगें",
      download_rx: "प्रिंट / PDF पर्ची",
      download_discharge: "प्रिंट / PDF डिस्चार्ज",
      req_reschedule: "समय बदलें",
      book_lab: "+ लैब / घर से सैंपल बुक करें",
      req_appt: "+ स्लॉट मांगें",
      live_queue: "लाइव OPD / कीमो टोकन कतार",
      no_dx_note: "केवल जानकारी हेतु — किसी भी दवा या इलाज में बदलाव के लिए अपने ऑन्कोलॉजिस्ट से सलाह लें।",
    },
    te: {
      nav_today: "నేటి ఆరోగ్యం",
      nav_rooms: "కేర్ రూమ్స్",
      nav_vault: "వాల్ట్ & ER",
      nav_ai: "ఆంకోగైడ్ AI",
      nav_admin: "హాస్పిటల్ ఇన్‌టేక్ డెస్క్",
      nav_clinician: "డాక్టర్ డెస్క్",
      nav_family_home: "కుటుంబ సహాయం",
      nav_family_room: "ఫ్యామిలీ రూమ్",
      checkin_title: "1-నిమిషం ఆరోగ్య తనిఖీ",
      checkin_submit: "నేటి తనిఖీ సేవ్ చేయండి",
      hydration_title: "రోజువారీ నీరు & ఆరోగ్యం",
      cycle_title: "కీమో సైకిల్ & రోగనిరోధక రక్షణ",
      triage_title: "అత్యవసర హెచ్చరికలు (SOS)",
      meds_title: "నేటి మందులు & ఉపశమన సూచనలు",
      appts_title: "అపాయింట్‌మెంట్లు, టోకెన్ క్యూ & ల్యాబ్",
      bodymap_title: "3D శరీర పటం · నొప్పి/తిమ్మిరి గుర్తించండి",
      er_card_title: "డిజిటల్ ER ఎమర్జెన్సీ కార్డ్",
      visit_summary_title: "28-రోజుల డాక్టర్ విజిట్ సారాంశం",
      vault_reports_tab: "రిపోర్టులు & సారాంశం",
      vault_rx_tab: "ఇ-ప్రిస్క్రిప్షన్ & రిఫిల్",
      vault_timeline_tab: "చికిత్స టైమ్‌లైన్ & డిశ్చార్జ్",
      vault_billing_tab: "బిల్లింగ్ & ఇన్సూరెన్స్",
      req_refill: "మందుల రిఫిల్ అభ్యర్థించండి",
      download_rx: "ప్రింట్ / PDF ప్రిస్క్రిప్షన్",
      download_discharge: "ప్రింట్ / PDF డిశ్చార్జ్",
      req_reschedule: "తేదీ మార్చండి",
      book_lab: "+ ల్యాబ్ / ఇంటి నుండి శాంపిల్ బుక్ చేయండి",
      req_appt: "+ స్లాట్ కోరండి",
      live_queue: "లైవ్ OPD / కీమో టోకెన్ క్యూ",
      no_dx_note: "సమాచారం కోసం మాత్రమే — వైద్య నిర్ణయాల కోసం ఎల్లప్పుడూ మీ ఆంకాలజిస్ట్‌ను సంప్రదించండి.",
    },
    ta: {
      nav_today: "இன்றைய நலம்",
      nav_rooms: "பராமரிப்பு அறைகள்",
      nav_vault: "வால்ட் & ER",
      nav_ai: "ஆன்கோகைட் AI",
      nav_admin: "மருத்துவமனை சேர்க்கை பிரிவு",
      nav_clinician: "மருத்துவர் பிரிவு",
      nav_family_home: "குடும்ப உதவி",
      nav_family_room: "குடும்ப அறை",
      checkin_title: "1-நிமிட புற்றுநோய் நல சோதனை",
      checkin_submit: "இன்றைய சோதனையை சேமி",
      hydration_title: "தினசரி நீர் & செயல்பாடு",
      cycle_title: "கீமோ சுழற்சி & பாதுகாப்பு",
      triage_title: "அவசர எச்சரிக்கை (SOS)",
      meds_title: "இன்றைய மருந்துகள் & ஆலோசனை",
      appts_title: "சந்திப்புகள், டோக்கன் வரிசை & ஆய்வகம்",
      bodymap_title: "3D உடல் வரைபடம் · வலி இடத்தை தொடவும்",
      er_card_title: "டிஜிட்டல் ER அவசர அட்டை",
      visit_summary_title: "28-நாள் மருத்துவர் சுருக்கம்",
      vault_reports_tab: "அறிக்கைகள் & சுருக்கம்",
      vault_rx_tab: "மருந்து சீட்டு & ரீஃபில்",
      vault_timeline_tab: "சிகிச்சை காலவரிசை & டிஸ்சார்ஜ்",
      vault_billing_tab: "பில்லிங் & காப்பீடு",
      req_refill: "மருந்து ரீஃபில் கோரு",
      download_rx: "அச்சு / PDF மருந்து சீட்டு",
      download_discharge: "அச்சு / PDF சுருக்கம்",
      req_reschedule: "நேரம் மாற்று",
      book_lab: "+ ஆய்வகம் / வீட்டு ரத்த பரிசோதனை",
      req_appt: "+ நேரம் கோரு",
      live_queue: "நேரலை OPD / கீமோ டோக்கன் வரிசை",
      no_dx_note: "தகவல் உதவிக்கு மட்டுமே — மருத்துவ முடிவுகளுக்கு உங்கள் புற்றுநோய் மருத்துவரை அணுகவும்.",
    },
  };

  function getLang() {
    return currentLang;
  }

  function t(key) {
    return (DICT[currentLang] && DICT[currentLang][key]) || DICT.en[key] || key;
  }

  function applyStaticTranslations(me) {
    const isFamily = me?.role === "family";
    const setBtnText = (id, key) => {
      const btn = document.getElementById(id);
      if (!btn) return;
      const svg = btn.querySelector("svg");
      if (svg) {
        btn.replaceChildren(svg, document.createTextNode(` ${t(key)}`));
      } else {
        btn.textContent = t(key);
      }
    };
    setBtnText("mode-admin-btn", "nav_admin");
    setBtnText("mode-clinician-btn", "nav_clinician");
    setBtnText("mode-hud-btn", isFamily ? "nav_family_home" : "nav_today");
    setBtnText("mode-chat-btn", isFamily ? "nav_family_room" : "nav_rooms");
    setBtnText("mode-vault-btn", "nav_vault");
    setBtnText("agent-btn", "nav_ai");

    const sel = document.getElementById("lang-select");
    if (sel && sel.value !== currentLang) sel.value = currentLang;
  }

  async function setLang(lang, persist = true, rerender = true) {
    if (!["en", "hi", "te", "ta"].includes(lang)) return;
    currentLang = lang;
    try {
      localStorage.setItem(STORAGE_KEY, lang);
    } catch (_) {}
    document.documentElement.lang = lang;
    applyStaticTranslations(ns.chat?.getCurrentUser?.());
    if (persist && ns.api?.getToken?.()) {
      ns.api.patch("/api/users/me", { preferred_language: lang }).catch(() => {});
    }
    if (rerender && ns.medical?.refreshHud) ns.medical.refreshHud();
  }

  ns.i18n = {
    getLang,
    setLang,
    t,
    applyStaticTranslations,
  };
})(window.LanApp);
