const state = {
  patient: null,
  guestMode: false,
  selectedArea: "Andheri West",
  locations: [],
  symptoms: [],
  selectedSymptoms: new Set(),
  wizardStep: 1,
  severity: "Moderate",
  duration: "1–3 days",
  ageGroup: "Adult (18–59)",
  redFlag: "None",
  lastPrediction: null,
  doctors: [],
  currentClinicSpec: "All",
  chatContextSymptoms: [],
  pendingActionAfterAuth: null,
};

const CONCERNS = [
  { label: "Fever & Body Ache", syms: ["high_fever", "body_ache", "chills"] },
  { label: "Headache & Migraine", syms: ["throbbing_headache", "light_sensitivity", "nausea"] },
  { label: "Cold, Cough & Allergy", syms: ["runny_nose", "sneezing", "sore_throat"] },
  { label: "Stomach & Acidity", syms: ["abdominal_pain", "nausea", "heartburn"] },
  { label: "Skin Rash or Eye Issue", syms: ["skin_rash", "itching", "red_eyes"] },
  { label: "Breathing or Urinary", syms: ["shortness_of_breath", "wheezing", "burning_urination"] },
];

// --- NAVIGATION ---
document.querySelectorAll(".nav-link").forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab));
});
document.getElementById("brandHomeBtn").addEventListener("click", () => switchTab("checker"));

function switchTab(tabName) {
  document.querySelectorAll(".nav-link").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabName));
  document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${tabName}`));
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function createPinSvg(cls = "icon-svg icon-pin-sm") {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", cls);
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  path.setAttribute("fill", "currentColor");
  path.setAttribute(
    "d",
    "M12 2C8.13 2 5 5.13 5 9c0 5.25 7 13 7 13s7-7.75 7-13c0-3.87-3.13-7-7-7zm0 9.5a2.5 2.5 0 1 1 0-5 2.5 2.5 0 0 1 0 5z"
  );
  svg.appendChild(path);
  return svg;
}

// --- INIT ---
async function init() {
  const today = new Date().toISOString().split("T")[0];
  document.getElementById("bookDate").value = today;
  document.getElementById("bookDate").min = today;

  const [meRes, symRes] = await Promise.all([
    fetch("/api/me").then((r) => r.json()),
    fetch("/api/symptoms").then((r) => r.json()),
  ]);

  state.locations = meRes.locations || [];
  state.symptoms = symRes.symptoms || [];
  state.patient = meRes.patient || null;
  state.guestMode = Boolean(meRes.guest_mode);
  state.selectedArea = meRes.selected_area || "Andheri West";

  renderConcernCards();
  renderSymptoms();
  renderLocationChips();
  updateHeaderAuthAndArea();
  updateWizardUI();

  if (!state.patient && !state.guestMode) {
    document.getElementById("authScreen").classList.remove("hidden");
  } else if (!meRes.selected_area) {
    openLocationModal(true);
  }

  await loadClinicsPage();
  await loadAppointments();
  initWelcomeChat();
}

// --- AUTH SCREEN (OTP + Email + Guest) ---
function showAuthError(msg) {
  const box = document.getElementById("authErrorBox");
  box.textContent = msg;
  box.classList.remove("hidden");
}
function clearAuthError() {
  document.getElementById("authErrorBox").classList.add("hidden");
}

document.getElementById("openEmailAuthBtn").addEventListener("click", () => {
  clearAuthError();
  document.getElementById("otpAuthBox").classList.add("hidden");
  document.getElementById("emailAuthBox").classList.remove("hidden");
  document.getElementById("emailLoginForm").classList.remove("hidden");
  document.getElementById("emailRegisterForm").classList.add("hidden");
  document.getElementById("authCardTitle").textContent = "Sign In with Email";
});

document.getElementById("switchToEmailSignupBtn").addEventListener("click", () => {
  clearAuthError();
  document.getElementById("otpAuthBox").classList.add("hidden");
  document.getElementById("emailAuthBox").classList.remove("hidden");
  document.getElementById("emailLoginForm").classList.add("hidden");
  document.getElementById("emailRegisterForm").classList.remove("hidden");
  document.getElementById("authCardTitle").textContent = "Create MedAssist Account";
});

document.getElementById("toggleEmailSignupLink").addEventListener("click", () => {
  const isLoginHidden = document.getElementById("emailLoginForm").classList.contains("hidden");
  document.getElementById("emailLoginForm").classList.toggle("hidden", !isLoginHidden);
  document.getElementById("emailRegisterForm").classList.toggle("hidden", isLoginHidden);
  document.getElementById("toggleEmailSignupLink").textContent = isLoginHidden
    ? "New patient? Create account"
    : "Already have an account? Sign in";
  document.getElementById("authCardTitle").textContent = isLoginHidden ? "Sign In with Email" : "Create MedAssist Account";
});

document.getElementById("backToOtpBtn").addEventListener("click", () => {
  clearAuthError();
  document.getElementById("emailAuthBox").classList.add("hidden");
  document.getElementById("otpAuthBox").classList.remove("hidden");
  document.getElementById("authCardTitle").textContent = "Welcome to MedAssist";
});

document.getElementById("otpSendForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  clearAuthError();
  const phone = document.getElementById("otpPhoneInput").value;
  const res = await fetch("/api/otp/send", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ phone }),
  });
  const data = await res.json();
  if (!res.ok) return showAuthError(data.error || "Could not send OTP.");

  const banner = document.getElementById("demoOtpBanner");
  banner.textContent = `OTP sent to +91 ${data.phone} • Demo OTP: ${data.demo_otp}`;
  document.getElementById("otpVerifyForm").classList.remove("hidden");
  document.getElementById("otpCodeInput").value = data.demo_otp;
});

document.getElementById("otpVerifyForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  clearAuthError();
  const res = await fetch("/api/otp/verify", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      phone: document.getElementById("otpPhoneInput").value,
      otp: document.getElementById("otpCodeInput").value,
    }),
  });
  const data = await res.json();
  if (!res.ok) return showAuthError(data.error || "OTP verification failed.");
  await completeLogin(data);
});

document.getElementById("demoUserQuickBtn").addEventListener("click", async () => {
  clearAuthError();
  const res = await fetch("/api/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ identifier: "PAT-1001", password: "medassist123" }),
  });
  const data = await res.json();
  if (!res.ok) return showAuthError(data.error || "Demo login failed.");
  await completeLogin(data);
});

document.getElementById("emailLoginForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  clearAuthError();
  const res = await fetch("/api/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      identifier: document.getElementById("emailLoginId").value,
      password: document.getElementById("emailLoginPw").value,
    }),
  });
  const data = await res.json();
  if (!res.ok) return showAuthError(data.error || "Invalid credentials.");
  await completeLogin(data);
});

document.getElementById("emailRegisterForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  clearAuthError();
  const res = await fetch("/api/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      full_name: document.getElementById("regName").value,
      age: document.getElementById("regAge").value,
      phone: document.getElementById("regPhone").value,
      email: document.getElementById("regEmail").value,
      password: document.getElementById("regPassword").value,
    }),
  });
  const data = await res.json();
  if (!res.ok) return showAuthError(data.error || "Registration failed.");
  await completeLogin(data);
});

document.getElementById("continueGuestBtn").addEventListener("click", async () => {
  await fetch("/api/guest", { method: "POST" });
  state.guestMode = true;
  document.getElementById("authScreen").classList.add("hidden");
  updateHeaderAuthAndArea();
  openLocationModal(true);
});

async function completeLogin(data) {
  state.patient = data.patient;
  state.guestMode = false;
  if (data.selected_area) state.selectedArea = data.selected_area;
  document.getElementById("authScreen").classList.add("hidden");
  updateHeaderAuthAndArea();
  await loadAppointments();
  await loadClinicsPage();

  if (state.pendingActionAfterAuth) {
    const fn = state.pendingActionAfterAuth;
    state.pendingActionAfterAuth = null;
    fn();
  } else if (!data.selected_area) {
    openLocationModal(true);
  }
}

document.getElementById("headerSignInBtn").addEventListener("click", () => {
  document.getElementById("authScreen").classList.remove("hidden");
});

document.getElementById("logoutBtn").addEventListener("click", async () => {
  await fetch("/api/logout", { method: "POST" });
  state.patient = null;
  state.guestMode = false;
  updateHeaderAuthAndArea();
  await loadAppointments();
  document.getElementById("authScreen").classList.remove("hidden");
});

function updateHeaderAuthAndArea() {
  const chip = document.getElementById("userChip");
  const signInBtn = document.getElementById("headerSignInBtn");
  if (state.patient) {
    chip.classList.remove("hidden");
    signInBtn.classList.add("hidden");
    const chipText = document.getElementById("userChipText");
    chipText.textContent = state.patient.full_name;
    chipText.title = `${state.patient.full_name} (${state.patient.patient_id})`;
    document.getElementById("bookName").value = state.patient.full_name;
    document.getElementById("bookAge").value = state.patient.age;
    document.getElementById("bookPhone").value = state.patient.phone;
  } else {
    chip.classList.add("hidden");
    signInBtn.classList.remove("hidden");
  }

  const label = state.selectedArea === "All" ? "All Mumbai" : `${state.selectedArea}, Mumbai`;
  document.getElementById("headerAreaText").textContent = label;
  document.getElementById("reviewAreaLabel").textContent = label;
  document.getElementById("mapAreaBadge").textContent = label;
}

// --- BLINKIT / ZEPTO LOCATION PICKER ---
function openLocationModal(allowClose = true) {
  document.getElementById("closeLocationModalBtn").classList.toggle("hidden", !allowClose);
  document.getElementById("locationSearchInput").value = "";
  renderLocationChips();
  document.getElementById("locationModal").classList.remove("hidden");
}

document.getElementById("openLocationBtn").addEventListener("click", () => openLocationModal(true));
document.getElementById("closeLocationModalBtn").addEventListener("click", () => {
  document.getElementById("locationModal").classList.add("hidden");
});

document.getElementById("locationSearchInput").addEventListener("input", (e) => {
  renderLocationChips(e.target.value);
});

function renderLocationChips(query = "") {
  const grid = document.getElementById("locationChipsGrid");
  grid.innerHTML = "";
  const q = query.trim().toLowerCase();

  state.locations
    .filter((loc) => loc.area.toLowerCase().includes(q) || loc.pincode.includes(q))
    .forEach((loc) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "loc-chip" + (state.selectedArea === loc.area ? " active" : "");
      btn.appendChild(createPinSvg("icon-svg icon-pin-sm"));
      btn.appendChild(document.createTextNode(`${loc.area} • ${loc.pincode} • ${loc.clinics_nearby} clinics nearby`));
      btn.addEventListener("click", () => selectLocation(loc.area));
      grid.appendChild(btn);
    });
}

document.getElementById("detectGpsBtn").addEventListener("click", () => {
  const status = document.getElementById("gpsStatusText");
  status.classList.remove("hidden");
  status.textContent = "Detecting GPS coordinates...";

  const finishDetect = async (coords) => {
    const res = await fetch("/api/locations/detect", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(coords),
    });
    const data = await res.json();
    status.textContent = `Detected nearest Mumbai zone: ${data.area} (${data.location.pincode})`;
    setTimeout(() => selectLocation(data.area), 500);
  };

  if (navigator.geolocation) {
    navigator.geolocation.getCurrentPosition(
      (pos) => finishDetect({ lat: pos.coords.latitude, lng: pos.coords.longitude }),
      () => finishDetect({}),
      { timeout: 4000 }
    );
  } else {
    finishDetect({});
  }
});

async function selectLocation(area) {
  state.selectedArea = area;
  await fetch("/api/location", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ area }),
  });
  updateHeaderAuthAndArea();
  document.getElementById("locationModal").classList.add("hidden");
  await loadClinicsPage();
  if (!document.getElementById("triageResultView").classList.contains("hidden") && state.selectedSymptoms.size > 0) {
    await runPredictionFlow();
  }
}

// --- SCREEN 3: 5-STEP SYMPTOM WIZARD ---
function renderConcernCards() {
  const grid = document.getElementById("concernGrid");
  grid.innerHTML = "";
  CONCERNS.forEach((c) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "select-card";
    btn.innerHTML = `<div class="select-card-top"><strong>${c.label}</strong><span class="check-dot">✓</span></div><span>Pre-selects common related symptoms</span>`;
    btn.addEventListener("click", () => {
      grid.querySelectorAll(".select-card").forEach((x) => x.classList.remove("active"));
      btn.classList.add("active");
      c.syms.forEach((s) => state.selectedSymptoms.add(s));
      document.getElementById("selectedCount").textContent = `${state.selectedSymptoms.size} selected`;
      renderSymptoms();
    });
    grid.appendChild(btn);
  });
}

function renderSymptoms(filterText = "") {
  const grid = document.getElementById("symptomGrid");
  grid.innerHTML = "";
  const q = filterText.trim().toLowerCase();
  state.symptoms
    .filter((s) => s.label.toLowerCase().includes(q))
    .forEach((s) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "symptom-chip" + (state.selectedSymptoms.has(s.key) ? " selected" : "");
      btn.textContent = s.label;
      btn.addEventListener("click", () => {
        if (state.selectedSymptoms.has(s.key)) state.selectedSymptoms.delete(s.key);
        else state.selectedSymptoms.add(s.key);
        document.getElementById("selectedCount").textContent = `${state.selectedSymptoms.size} selected`;
        renderSymptoms(document.getElementById("symptomSearch").value);
      });
      grid.appendChild(btn);
    });
}

document.getElementById("symptomSearch").addEventListener("input", (e) => renderSymptoms(e.target.value));
document.getElementById("clearSymptomsBtn").addEventListener("click", () => {
  state.selectedSymptoms.clear();
  document.getElementById("selectedCount").textContent = "0 selected";
  renderSymptoms();
});

function bindOptionGroup(containerId, stateKey) {
  const wrap = document.getElementById(containerId);
  wrap.querySelectorAll("button").forEach((btn) => {
    btn.addEventListener("click", () => {
      wrap.querySelectorAll("button").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state[stateKey] = btn.dataset.val;
    });
  });
}
bindOptionGroup("severityOptions", "severity");
bindOptionGroup("durationOptions", "duration");
bindOptionGroup("ageGroupOptions", "ageGroup");
bindOptionGroup("redFlagOptions", "redFlag");

function updateWizardUI() {
  const pct = state.wizardStep * 20;
  document.getElementById("wizardStepText").textContent = `Step ${state.wizardStep} of 5`;
  document.getElementById("wizardBarFill").style.width = `${pct}%`;
  document.getElementById("wizardPctText").textContent = `${pct}%`;

  document.querySelectorAll(".wizard-step").forEach((el) => {
    el.classList.toggle("hidden", Number(el.dataset.step) !== state.wizardStep);
  });
  document.getElementById("wizardBackBtn").disabled = state.wizardStep === 1;
  document.getElementById("wizardNextBtn").textContent =
    state.wizardStep === 5 ? "View Triage Results →" : "Next Question →";

  if (state.wizardStep === 5) {
    const syms = Array.from(state.selectedSymptoms).map((s) => s.replaceAll("_", " ")).join(", ") || "General checkup";
    document.getElementById("wizardReviewBox").innerHTML =
      `<strong>Symptoms:</strong> ${syms}<br>` +
      `<strong>Severity &amp; Duration:</strong> ${state.severity} • ${state.duration}<br>` +
      `<strong>Profile:</strong> ${state.ageGroup} • Red Flags: ${state.redFlag}`;
  }
}

document.getElementById("wizardBackBtn").addEventListener("click", () => {
  if (state.wizardStep > 1) {
    state.wizardStep -= 1;
    updateWizardUI();
  }
});

document.getElementById("wizardNextBtn").addEventListener("click", async () => {
  if (state.wizardStep === 2 && state.selectedSymptoms.size === 0) {
    alert("Please select at least one symptom to continue.");
    return;
  }
  if (state.wizardStep < 5) {
    state.wizardStep += 1;
    updateWizardUI();
  } else {
    await runPredictionFlow();
  }
});

document.getElementById("retakeTriageBtn").addEventListener("click", () => {
  state.wizardStep = 1;
  updateWizardUI();
  document.getElementById("triageResultView").classList.add("hidden");
  document.getElementById("wizardView").classList.remove("hidden");
});

// --- SCREEN 4: TRIAGE RESULTS & CLINIC ROUTING ---
async function runPredictionFlow() {
  const syms = state.selectedSymptoms.size > 0 ? Array.from(state.selectedSymptoms) : ["low_fever"];
  const res = await fetch("/api/predict", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ symptoms: syms, area: state.selectedArea }),
  });
  const data = await res.json();
  state.lastPrediction = data;
  renderTriageResults(data);
}

function renderTriageResults(data) {
  document.getElementById("wizardView").classList.add("hidden");
  document.getElementById("triageResultView").classList.remove("hidden");

  const top = data.top_predictions[0];
  let urgency = data.urgency;
  if (state.redFlag === "Yes" || state.severity === "High") urgency = "High";

  const banner = document.getElementById("resultUrgencyBanner");
  banner.className = "urgency-tag";
  if (urgency === "High") {
    banner.classList.add("high");
    banner.textContent = "HIGH URGENCY • SEEK IMMEDIATE MEDICAL EVALUATION";
  } else if (urgency === "Medium") {
    banner.textContent = "MODERATE URGENCY • CONSULT WITHIN 24 HOURS";
  } else {
    banner.classList.add("low");
    banner.textContent = "LOW URGENCY • SELF-CARE & ROUTINE CONSULTATION";
  }

  document.getElementById("resultHeadline").textContent =
    `${urgency} Urgency: ${top.condition} (${top.confidence}% ML Match)`;
  document.getElementById("resultDescription").textContent =
    `${top.description} Recommended specialist: ${data.recommended_specialty}. If symptoms worsen, chest pain develops, or severe trouble breathing occurs, call 108 immediately.`;

  const chips = document.getElementById("resultMetaChips");
  chips.innerHTML = "";
  [state.ageGroup, `${state.severity} Severity`, state.duration, `${state.selectedArea}, Mumbai`].forEach((t) => {
    const s = document.createElement("span");
    s.className = "meta-chip";
    s.textContent = t;
    chips.appendChild(s);
  });

  document.getElementById("nearbyClinicsHeading").textContent =
    `Nearby Verified Hospitals & Clinics (${state.selectedArea})`;

  const ol = document.getElementById("resultPrecautionsList");
  ol.innerHTML = "";
  data.precautions.forEach((p) => {
    const li = document.createElement("li");
    li.textContent = p;
    ol.appendChild(li);
  });

  renderFilteredResultClinics("all");
}

document.getElementById("resultFilterChips").addEventListener("click", (e) => {
  const btn = e.target.closest(".filter-chip");
  if (!btn) return;
  document.querySelectorAll("#resultFilterChips .filter-chip").forEach((b) => b.classList.remove("active"));
  btn.classList.add("active");
  renderFilteredResultClinics(btn.dataset.filter);
});

function renderFilteredResultClinics(filterType) {
  const wrap = document.getElementById("resultClinicsList");
  wrap.innerHTML = "";
  if (!state.lastPrediction) return;

  let docs = state.lastPrediction.recommended_doctors || [];
  if (filterType === "er") docs = docs.filter((d) => d.is_er === 1);
  else if (filterType === "gp") docs = docs.filter((d) => d.specialty === "General Physician");
  else if (filterType === "spec") docs = docs.filter((d) => d.specialty === state.lastPrediction.recommended_specialty);

  if (docs.length === 0) {
    wrap.innerHTML = `<div class="clinic-card"><p class="muted" style="margin:0;">No clinics match that filter—click <strong>Open Now</strong> to view all nearby facilities.</p></div>`;
    return;
  }

  docs.forEach((doc) => wrap.appendChild(buildClinicCard(doc, true)));
}

function buildClinicCard(doc, showTwoButtons = false) {
  const card = document.createElement("div");
  card.className = "clinic-card";

  const left = document.createElement("div");
  left.className = "clinic-info";
  const inSelectedArea = !state.selectedArea || state.selectedArea === "All" || doc.area === state.selectedArea;
  const distText = inSelectedArea
    ? `📍 ${doc.distance_km} km away • ${doc.location}`
    : `📍 ${doc.area} Referral • ${doc.location}`;
  left.innerHTML =
    `<div class="clinic-name">${doc.hospital_name || doc.name}</div>` +
    `<div class="clinic-meta">${doc.name} • ${doc.specialty} • ★ ${doc.rating} • ₹${doc.fee}</div>` +
    `<div class="clinic-meta">${distText}</div>` +
    `<div class="clinic-status-line">🕒 Open Now • ${doc.is_er ? "24/7 Emergency Care" : "Outpatient Clinic"}</div>` +
    `<div class="clinic-wait-line">Est. Wait Time: ~${doc.wait_mins} mins</div>` +
    `<div class="clinic-partner">✔ Verified MedAssist Partner</div>`;

  const right = document.createElement("div");
  right.className = "clinic-actions";

  const dirLink = document.createElement("a");
  dirLink.className = "btn-outline-sm";
  dirLink.target = "_blank";
  dirLink.rel = "noopener noreferrer";
  dirLink.href = `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent((doc.hospital_name || doc.name) + " " + doc.location)}`;
  dirLink.textContent = "🧭 Get Directions";

  const btnPair = document.createElement("div");
  btnPair.className = "clinic-btn-pair";

  if (showTwoButtons) {
    const teleBtn = document.createElement("button");
    teleBtn.type = "button";
    teleBtn.className = "btn-teal";
    teleBtn.textContent = "Book Teleconsult";
    teleBtn.addEventListener("click", () => requireAuthThen(() => openBookingModal(doc, "Teleconsult")));
    btnPair.appendChild(teleBtn);
  }

  const bookBtn = document.createElement("button");
  bookBtn.type = "button";
  bookBtn.className = "btn-teal";
  bookBtn.textContent = "Book Appointment";
  bookBtn.addEventListener("click", () => requireAuthThen(() => openBookingModal(doc, "In-Person Visit")));
  btnPair.appendChild(bookBtn);

  right.append(dirLink, btnPair);
  card.append(left, right);
  return card;
}

// --- REQUIRE LOGIN ONLY WHEN SAVING / BOOKING (Frictionless Guest UX) ---
function requireAuthThen(actionFn) {
  if (state.patient) {
    actionFn();
    return;
  }
  state.pendingActionAfterAuth = actionFn;
  document.getElementById("authScreen").classList.remove("hidden");
}

document.getElementById("downloadPdfBtn").addEventListener("click", () => {
  requireAuthThen(() => {
    if (!state.lastPrediction) return;
    const top = state.lastPrediction.top_predictions[0];
    printSummaryReport({
      ticket_code: "TRIAGE-REPORT",
      status: "Completed Assessment",
      patient_name: state.patient.full_name,
      patient_age: state.patient.age,
      patient_phone: state.patient.phone,
      doctor_name: state.lastPrediction.recommended_specialty,
      specialty: state.selectedArea,
      location: `${state.selectedArea}, Mumbai`,
      appointment_date: new Date().toISOString().split("T")[0],
      appointment_slot: "Pre-Visit Triage",
      fee: "N/A",
      predicted_condition: `${top.condition} (${top.confidence}%)`,
      urgency_level: state.lastPrediction.urgency,
      symptoms_summary: Array.from(state.selectedSymptoms).map((s) => s.replaceAll("_", " ")).join(", "),
    });
  });
});

// --- FIND CLINICS PAGE ---
async function loadClinicsPage(spec = state.currentClinicSpec) {
  state.currentClinicSpec = spec;
  const includeNearby = document.getElementById("includeNearbyToggle").checked;
  const params = new URLSearchParams();
  if (spec && spec !== "All") params.set("specialty", spec);
  if (state.selectedArea) params.set("area", state.selectedArea);
  if (includeNearby) params.set("include_nearby", "true");

  const data = await fetch(`/api/doctors?${params.toString()}`).then((r) => r.json());
  state.doctors = data.doctors || [];

  const allDocs = (await fetch("/api/doctors?area=All").then((r) => r.json())).doctors || [];
  const filterWrap = document.getElementById("clinicSpecFilters");
  filterWrap.innerHTML = "";
  ["All", ...new Set(allDocs.map((d) => d.specialty))].forEach((s) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "filter-chip" + (s === state.currentClinicSpec ? " active" : "");
    b.textContent = s;
    b.addEventListener("click", () => loadClinicsPage(s));
    filterWrap.appendChild(b);
  });

  document.getElementById("findClinicsTitle").textContent = `Verified Hospitals & Clinics — ${state.selectedArea}`;
  document.getElementById("findClinicsSub").textContent = data.fallback_used
    ? `No ${spec} directly in ${state.selectedArea} — showing nearest Mumbai specialists.`
    : `Showing ${state.doctors.length} verified doctors near ${state.selectedArea}, Mumbai.`;

  renderAllClinicsList();
}

document.getElementById("includeNearbyToggle").addEventListener("change", () => loadClinicsPage());
document.getElementById("clinicSearchInput").addEventListener("input", renderAllClinicsList);

function renderAllClinicsList() {
  const wrap = document.getElementById("allClinicsList");
  wrap.innerHTML = "";
  const q = document.getElementById("clinicSearchInput").value.trim().toLowerCase();
  const list = state.doctors.filter(
    (d) =>
      d.name.toLowerCase().includes(q) ||
      (d.hospital_name || "").toLowerCase().includes(q) ||
      d.specialty.toLowerCase().includes(q)
  );
  if (list.length === 0) {
    wrap.innerHTML = `<p class="muted">No matching clinics found.</p>`;
    return;
  }
  list.forEach((doc) => wrap.appendChild(buildClinicCard(doc, false)));
}

// --- BOOKING MODAL ---
function openBookingModal(doc, visitType) {
  document.getElementById("bookingSuccessCard").classList.add("hidden");
  document.getElementById("bookModalTitle").textContent = `${visitType}: ${doc.hospital_name || doc.name}`;
  document.getElementById("bookModalSub").textContent = `${doc.name} (${doc.specialty}) • ${doc.area} • ₹${doc.fee}`;
  document.getElementById("bookDoctorId").value = String(doc.id);

  const slotSel = document.getElementById("bookSlot");
  slotSel.innerHTML = "";
  doc.slots_list.forEach((s) => {
    const o = document.createElement("option");
    o.value = s;
    o.textContent = s;
    slotSel.appendChild(o);
  });

  if (state.selectedSymptoms.size > 0) {
    document.getElementById("bookSymptoms").value = Array.from(state.selectedSymptoms).map((s) => s.replaceAll("_", " ")).join(", ");
  }
  if (state.lastPrediction) {
    document.getElementById("bookCondition").value = state.lastPrediction.top_predictions[0].condition;
    document.getElementById("bookUrgency").value = state.lastPrediction.urgency;
  }
  document.getElementById("bookingModal").classList.remove("hidden");
}

document.getElementById("closeBookingModalBtn").addEventListener("click", () => {
  document.getElementById("bookingModal").classList.add("hidden");
});

document.getElementById("bookingForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const res = await fetch("/api/appointments", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      doctor_id: document.getElementById("bookDoctorId").value,
      patient_name: document.getElementById("bookName").value,
      patient_age: document.getElementById("bookAge").value,
      patient_phone: document.getElementById("bookPhone").value,
      appointment_date: document.getElementById("bookDate").value,
      appointment_slot: document.getElementById("bookSlot").value,
      symptoms_summary: document.getElementById("bookSymptoms").value,
      predicted_condition: document.getElementById("bookCondition").value,
      urgency_level: document.getElementById("bookUrgency").value,
    }),
  });
  const data = await res.json();
  if (!res.ok) return alert(data.error || "Booking failed.");

  const appt = data.appointment;
  const banner = document.getElementById("bookingSuccessCard");
  banner.classList.remove("hidden");
  banner.innerHTML = "";
  const title = document.createElement("strong");
  title.textContent = `Appointment Confirmed! Ticket: ${appt.ticket_code}`;
  const sub = document.createElement("div");
  sub.textContent = `${appt.hospital_name || appt.doctor_name} (${appt.doctor_name}) • ${appt.appointment_date} at ${appt.appointment_slot}`;
  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "btn-teal";
  btn.style.marginTop = "8px";
  btn.textContent = "Print / Save PDF Pre-Visit Report";
  btn.addEventListener("click", () => printSummaryReport(appt));
  banner.append(title, sub, btn);

  await loadAppointments();
});

// --- CHATBOT ---
function initWelcomeChat() {
  const container = document.getElementById("chatMessages");
  container.innerHTML = "";
  state.chatContextSymptoms = [];
  appendChatMessage("bot", "Hello! I'm MedAssist. Tell me your symptoms in plain English and I'll guide you to a verified clinic nearby.");
  renderQuickReplies(["Fever and body ache", "Throbbing headache & nausea", "Heartburn after meals", "Show available doctors"]);
}

function appendChatMessage(sender, text, extra = {}) {
  const container = document.getElementById("chatMessages");
  const bubble = document.createElement("div");
  bubble.className = `msg ${sender === "user" ? "msg-user" : "msg-bot"}`;
  bubble.textContent = text.replace(/\*\*/g, "");
  if (sender === "bot" && extra.recommended_specialty) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "msg-action-btn";
    btn.textContent = `Find ${extra.recommended_specialty} in ${state.selectedArea} →`;
    btn.addEventListener("click", async () => {
      await loadClinicsPage(extra.recommended_specialty);
      switchTab("clinics");
    });
    bubble.appendChild(document.createElement("br"));
    bubble.appendChild(btn);
  }
  container.appendChild(bubble);
  container.scrollTop = container.scrollHeight;
}

function renderQuickReplies(items) {
  const wrap = document.getElementById("chatQuickReplies");
  wrap.innerHTML = "";
  (items || []).forEach((label) => {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "quick-chip";
    chip.textContent = label;
    chip.addEventListener("click", () => sendChatMessage(label));
    wrap.appendChild(chip);
  });
}

async function sendChatMessage(text) {
  const trimmed = text.trim();
  if (!trimmed) return;
  appendChatMessage("user", trimmed);
  document.getElementById("chatInput").value = "";
  const res = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message: trimmed, context_symptoms: state.chatContextSymptoms, area: state.selectedArea }),
  });
  const data = await res.json();
  state.chatContextSymptoms = data.detected_symptoms || [];
  appendChatMessage("bot", data.reply || "Error", data);
  renderQuickReplies(data.quick_replies || []);
}

document.getElementById("chatForm").addEventListener("submit", (e) => {
  e.preventDefault();
  sendChatMessage(document.getElementById("chatInput").value);
});
document.getElementById("resetChatBtn").addEventListener("click", initWelcomeChat);

// --- EMERGENCY 108 MODAL ---
document.querySelectorAll(".call-108-trigger").forEach((btn) => {
  btn.addEventListener("click", () => document.getElementById("emergencyModal").classList.remove("hidden"));
});
document.getElementById("closeEmergencyBtn").addEventListener("click", () => {
  document.getElementById("emergencyModal").classList.add("hidden");
});

// --- APPOINTMENTS & PRINT ---
async function loadAppointments() {
  const wrap = document.getElementById("appointmentsList");
  if (!state.patient) {
    document.getElementById("apptCountBadge").textContent = "0";
    wrap.innerHTML = `<p class="muted">You are currently browsing as Guest. <button class="link-teal" type="button" onclick="document.getElementById('authScreen').classList.remove('hidden')">Sign in with Mobile OTP or Email</button> to view saved tickets &amp; health records.</p>`;
    return;
  }
  const data = await fetch("/api/appointments").then((r) => r.json());
  const list = data.appointments || [];
  document.getElementById("apptCountBadge").textContent = String(list.filter((a) => a.status === "Confirmed").length);

  wrap.innerHTML = "";
  if (list.length === 0) {
    wrap.innerHTML = `<p class="muted">No appointments booked yet. Run Symptom Checker or open Find Clinics to book.</p>`;
    return;
  }
  list.forEach((appt) => {
    const card = document.createElement("div");
    card.className = "appt-card";
    const left = document.createElement("div");
    left.innerHTML = `<strong>${appt.ticket_code} — ${appt.patient_name} (${appt.status})</strong><div class="muted small">${appt.hospital_name || appt.doctor_name} • ${appt.doctor_name} (${appt.specialty}) | ${appt.appointment_date} at ${appt.appointment_slot}</div>`;
    const actions = document.createElement("div");
    actions.className = "appt-actions";
    const pBtn = document.createElement("button");
    pBtn.type = "button";
    pBtn.className = "btn-outline-sm";
    pBtn.textContent = "Print Report";
    pBtn.addEventListener("click", () => printSummaryReport(appt));
    actions.appendChild(pBtn);
    if (appt.status === "Confirmed") {
      const cBtn = document.createElement("button");
      cBtn.type = "button";
      cBtn.className = "btn-danger";
      cBtn.textContent = "Cancel";
      cBtn.addEventListener("click", async () => {
        await fetch(`/api/appointments/${appt.ticket_code}/cancel`, { method: "POST" });
        await loadAppointments();
      });
      actions.appendChild(cBtn);
    }
    card.append(left, actions);
    wrap.appendChild(card);
  });
}

function printSummaryReport(appt) {
  const area = document.getElementById("printReportArea");
  area.innerHTML = "";
  const h1 = document.createElement("h1");
  h1.textContent = "MedAssist Mumbai — Health Triage & Appointment Summary";
  area.append(h1, document.createElement("hr"));
  [
    ["Ticket / Report ID", appt.ticket_code],
    ["Patient", `${appt.patient_name} (Age ${appt.patient_age}, ${appt.patient_phone})`],
    ["Facility / Doctor", `${appt.hospital_name || appt.doctor_name} — ${appt.doctor_name} (${appt.specialty})`],
    ["Location", appt.location],
    ["Schedule", `${appt.appointment_date} at ${appt.appointment_slot}`],
    ["AI Triage Assessment", appt.predicted_condition || "General Consultation"],
    ["Urgency", appt.urgency_level || "Low"],
    ["Reported Symptoms", appt.symptoms_summary || "N/A"],
  ].forEach(([k, v]) => {
    const p = document.createElement("p");
    p.innerHTML = `<strong>${k}:</strong> `;
    p.appendChild(document.createTextNode(String(v)));
    area.appendChild(p);
  });
  window.print();
}

init();
