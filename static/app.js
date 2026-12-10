const state = {
  patient: null,
  selectedArea: "",
  areas: [],
  symptoms: [],
  selectedSymptoms: new Set(),
  doctors: [],
  selectedDoctorId: null,
  currentSpecialtyFilter: "All",
  chatContextSymptoms: [],
  lastPrediction: null,
};

const TAB_TITLES = {
  checker: "Symptom Checker",
  chatbot: "MedAssist AI Chatbot",
  doctors: "Doctors & Booking",
  appointments: "My Appointments",
};

// Navigation (sidebar + left blue rail)
document.querySelectorAll(".nav-btn, .rail-btn").forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab));
});

document.getElementById("sidebarBookShortcut").addEventListener("click", () => switchTab("doctors"));
document.getElementById("sidebarLocShortcut").addEventListener("click", () => openLocationModal(true));

function switchTab(tabName) {
  document.querySelectorAll(".nav-btn, .rail-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === tabName);
  });
  document.querySelectorAll(".tab-panel").forEach((p) => {
    p.classList.toggle("active", p.id === `tab-${tabName}`);
  });
  document.getElementById("pageTitle").textContent = TAB_TITLES[tabName] || "MedAssist";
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

// Initialize app
async function init() {
  const today = new Date().toISOString().split("T")[0];
  document.getElementById("bookDate").value = today;
  document.getElementById("bookDate").min = today;

  const [meRes, symRes] = await Promise.all([
    fetch("/api/me").then((r) => r.json()),
    fetch("/api/symptoms").then((r) => r.json()),
  ]);

  state.areas = meRes.areas || [];
  state.symptoms = symRes.symptoms || [];
  state.patient = meRes.patient || null;
  state.selectedArea = meRes.selected_area || "";

  renderSymptoms();
  renderLocationOptions();
  updateUserUI();

  if (!state.patient) {
    document.getElementById("authModal").classList.remove("hidden");
  } else if (!state.selectedArea) {
    openLocationModal(false);
  } else {
    await fetch("/api/location", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ area: state.selectedArea }),
    });
  }

  await loadDoctors();
  await loadAppointments();
  initWelcomeChat();
}

// --- PATIENT AUTH (Image 2 Split UI) ---
document.querySelectorAll(".pw-toggle").forEach((btn) => {
  btn.addEventListener("click", () => {
    const input = document.getElementById(btn.dataset.target);
    input.type = input.type === "password" ? "text" : "password";
  });
});

document.getElementById("showRegisterTabBtn").addEventListener("click", () => {
  document.getElementById("authHeading").textContent = "Create Account";
  document.getElementById("registerForm").classList.remove("hidden");
  document.getElementById("loginForm").classList.add("hidden");
});

document.getElementById("showLoginTabBtn").addEventListener("click", () => {
  document.getElementById("authHeading").textContent = "Sign In";
  document.getElementById("loginForm").classList.remove("hidden");
  document.getElementById("registerForm").classList.add("hidden");
});

document.getElementById("demoLoginBtn").addEventListener("click", () => {
  document.getElementById("loginIdentifier").value = "PAT-1001";
  document.getElementById("loginPassword").value = "medassist123";
  document.getElementById("loginForm").requestSubmit();
});

document.getElementById("loginForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const errBox = document.getElementById("loginError");
  errBox.classList.add("hidden");

  const res = await fetch("/api/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      identifier: document.getElementById("loginIdentifier").value,
      password: document.getElementById("loginPassword").value,
    }),
  });
  const data = await res.json();
  if (!res.ok) {
    errBox.textContent = data.error || "Sign in failed.";
    errBox.classList.remove("hidden");
    return;
  }

  state.patient = data.patient;
  state.selectedArea = data.selected_area || state.selectedArea;
  document.getElementById("authModal").classList.add("hidden");
  updateUserUI();

  if (!state.selectedArea) {
    openLocationModal(false);
  }
  await loadDoctors();
  await loadAppointments();
});

document.getElementById("registerForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const errBox = document.getElementById("registerError");
  errBox.classList.add("hidden");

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
  if (!res.ok) {
    errBox.textContent = data.error || "Registration failed.";
    errBox.classList.remove("hidden");
    return;
  }

  state.patient = data.patient;
  document.getElementById("authModal").classList.add("hidden");
  updateUserUI();
  openLocationModal(false);
  await loadAppointments();
});

document.getElementById("logoutBtn").addEventListener("click", async () => {
  await fetch("/api/logout", { method: "POST" });
  state.patient = null;
  updateUserUI();
  document.getElementById("authModal").classList.remove("hidden");
  await loadAppointments();
});

function updateUserUI() {
  const chip = document.getElementById("userChip");
  const text = document.getElementById("userChipText");
  if (state.patient) {
    chip.classList.remove("hidden");
    text.textContent = `${state.patient.full_name} (${state.patient.patient_id})`;
    document.getElementById("bookName").value = state.patient.full_name;
    document.getElementById("bookAge").value = state.patient.age;
    document.getElementById("bookPhone").value = state.patient.phone;
  } else {
    chip.classList.add("hidden");
  }
  updateHeaderAreaText();
}

// --- MUMBAI LOCATION SELECTOR ---
function updateHeaderAreaText() {
  const el = document.getElementById("headerAreaText");
  if (!state.selectedArea) {
    el.textContent = "Select Mumbai Area ▾";
  } else if (state.selectedArea === "All") {
    el.textContent = "All Mumbai Areas ▾";
  } else {
    el.textContent = `${state.selectedArea}, Mumbai ▾`;
  }
}

function renderLocationOptions() {
  const grid = document.getElementById("locationGrid");
  grid.innerHTML = "";
  const options = [...state.areas, "All"];
  options.forEach((area) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "loc-option-btn" + (state.selectedArea === area ? " active" : "");
    btn.appendChild(createPinSvg("icon-svg icon-pin-sm"));
    btn.appendChild(document.createTextNode(area === "All" ? "All Mumbai" : area));
    btn.addEventListener("click", () => selectMumbaiArea(area));
    grid.appendChild(btn);
  });
}

function openLocationModal(allowClose = true) {
  renderLocationOptions();
  document.getElementById("closeLocationModalBtn").classList.toggle("hidden", !allowClose);
  document.getElementById("locationModal").classList.remove("hidden");
}

document.getElementById("openLocationBtn").addEventListener("click", () => openLocationModal(true));
document.getElementById("closeLocationModalBtn").addEventListener("click", () => {
  document.getElementById("locationModal").classList.add("hidden");
});

async function selectMumbaiArea(area) {
  state.selectedArea = area;
  localStorage.setItem("medassist_area", area);
  await fetch("/api/location", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ area }),
  });
  updateHeaderAreaText();
  document.getElementById("locationModal").classList.add("hidden");
  await loadDoctors();
}

// --- SYMPTOM CHECKER ---
function renderSymptoms(filterText = "") {
  const grid = document.getElementById("symptomGrid");
  grid.innerHTML = "";
  const query = filterText.trim().toLowerCase();

  state.symptoms
    .filter((s) => s.label.toLowerCase().includes(query))
    .forEach((s) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "symptom-chip" + (state.selectedSymptoms.has(s.key) ? " selected" : "");
      btn.textContent = s.label;
      btn.addEventListener("click", () => {
        if (state.selectedSymptoms.has(s.key)) {
          state.selectedSymptoms.delete(s.key);
        } else {
          state.selectedSymptoms.add(s.key);
        }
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
  document.getElementById("symptomSearch").value = "";
  renderSymptoms();
});

document.getElementById("analyzeBtn").addEventListener("click", async () => {
  if (state.selectedSymptoms.size === 0) {
    alert("Please select at least one symptom first.");
    return;
  }

  const res = await fetch("/api/predict", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      symptoms: Array.from(state.selectedSymptoms),
      area: state.selectedArea,
    }),
  });
  const data = await res.json();
  if (!res.ok) {
    alert(data.error || "Prediction failed.");
    return;
  }

  state.lastPrediction = data;
  renderPrediction(data);
});

function renderPrediction(data) {
  document.getElementById("predictionEmpty").classList.add("hidden");
  document.getElementById("predictionResult").classList.remove("hidden");

  const badge = document.getElementById("urgencyBadge");
  badge.classList.remove("hidden", "urgency-low", "urgency-medium", "urgency-high");
  badge.textContent = `${data.urgency} Urgency`;
  badge.classList.add(`urgency-${data.urgency.toLowerCase()}`);

  const list = document.getElementById("conditionsList");
  list.innerHTML = "";
  data.top_predictions.forEach((pred) => {
    const item = document.createElement("div");
    item.className = "condition-item";

    const top = document.createElement("div");
    top.className = "condition-top";
    const nameSpan = document.createElement("span");
    nameSpan.textContent = pred.condition;
    const pctSpan = document.createElement("span");
    pctSpan.textContent = `${pred.confidence}%`;
    top.append(nameSpan, pctSpan);

    const track = document.createElement("div");
    track.className = "bar-track";
    const fill = document.createElement("div");
    fill.className = "bar-fill";
    fill.style.width = `${Math.max(pred.confidence, 4)}%`;
    track.appendChild(fill);

    const desc = document.createElement("div");
    desc.className = "muted small";
    desc.style.marginBottom = "0";
    desc.textContent = pred.description;

    item.append(top, track, desc);
    list.appendChild(item);
  });

  document.getElementById("recSpecialistText").textContent = data.recommended_specialty;
  const areaLabel = state.selectedArea && state.selectedArea !== "All" ? state.selectedArea : "Mumbai";
  const areaNote = document.getElementById("recAreaNote");
  if (data.doctors_fallback_used && state.selectedArea && state.selectedArea !== "All") {
    areaNote.textContent = `No ${data.recommended_specialty} directly in ${state.selectedArea} — showing nearest Mumbai specialists.`;
  } else {
    areaNote.textContent = `Available specialists near ${areaLabel}.`;
  }

  const precList = document.getElementById("precautionsList");
  precList.innerHTML = "";
  data.precautions.forEach((p) => {
    const li = document.createElement("li");
    li.textContent = p;
    precList.appendChild(li);
  });
}

document.getElementById("bookFromPredictionBtn").addEventListener("click", async () => {
  if (!state.lastPrediction) return;
  await prefillBooking(
    state.lastPrediction.recommended_specialty,
    state.lastPrediction.selected_symptoms.map((s) => s.replaceAll("_", " ")).join(", "),
    state.lastPrediction.top_predictions[0].condition,
    state.lastPrediction.urgency
  );
  switchTab("doctors");
});

// --- CHATBOT ---
function initWelcomeChat() {
  const container = document.getElementById("chatMessages");
  container.innerHTML = "";
  state.chatContextSymptoms = [];
  appendChatMessage(
    "bot",
    "Hello! I'm MedAssist, your AI triage assistant. Tell me how you're feeling (e.g., 'I have a throbbing headache and nausea') and I'll match you to a nearby Mumbai specialist."
  );
  renderQuickReplies([
    "Fever and body ache",
    "Throbbing headache & nausea",
    "Heartburn after meals",
    "Show available doctors",
  ]);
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
    btn.textContent = `Book ${extra.recommended_specialty} →`;
    btn.addEventListener("click", async () => {
      const symText = (extra.detected_symptoms || []).map((s) => s.replaceAll("_", " ")).join(", ");
      await prefillBooking(
        extra.recommended_specialty,
        symText,
        extra.predicted_condition || "",
        extra.urgency || "Low"
      );
      switchTab("doctors");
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
    body: JSON.stringify({
      message: trimmed,
      context_symptoms: state.chatContextSymptoms,
      area: state.selectedArea,
    }),
  });
  const data = await res.json();
  if (!res.ok) {
    appendChatMessage("bot", data.error || "Sorry, something went wrong.");
    return;
  }

  state.chatContextSymptoms = data.detected_symptoms || [];
  appendChatMessage("bot", data.reply, data);
  renderQuickReplies(data.quick_replies || []);
}

document.getElementById("chatForm").addEventListener("submit", (e) => {
  e.preventDefault();
  sendChatMessage(document.getElementById("chatInput").value);
});

document.getElementById("resetChatBtn").addEventListener("click", initWelcomeChat);

// --- DOCTORS SHOWCASE CAROUSEL (Image 1 + Image 3 Style) ---
function doctorInitials(name) {
  const clean = name.replace(/^Dr\.\s*/i, "").trim().split(/\s+/);
  return clean.slice(0, 2).map((w) => w[0]?.toUpperCase() || "").join("");
}

async function loadDoctors(specialty = state.currentSpecialtyFilter) {
  state.currentSpecialtyFilter = specialty;
  const includeNearby = document.getElementById("includeNearbyToggle").checked;
  const params = new URLSearchParams();
  if (specialty && specialty !== "All") params.set("specialty", specialty);
  if (state.selectedArea) params.set("area", state.selectedArea);
  if (includeNearby) params.set("include_nearby", "true");

  const data = await fetch(`/api/doctors?${params.toString()}`).then((r) => r.json());
  state.doctors = data.doctors || [];

  const allData = await fetch("/api/doctors?area=All").then((r) => r.json());
  renderSpecialtyFilters(allData.doctors || []);

  const sub = document.getElementById("doctorsAreaSubtitle");
  if (!state.selectedArea || state.selectedArea === "All") {
    sub.textContent = `Showing ${state.doctors.length} specialists across Mumbai`;
  } else if (data.fallback_used) {
    sub.textContent = `No ${specialty} directly in ${state.selectedArea} — showing nearest Mumbai specialists`;
  } else {
    sub.textContent = `Showing specialists near ${state.selectedArea}, Mumbai`;
  }

  if (state.doctors.length > 0) {
    const stillValid = state.doctors.some((d) => d.id === state.selectedDoctorId);
    if (!stillValid) {
      state.selectedDoctorId = state.doctors[0].id;
    }
  } else {
    state.selectedDoctorId = null;
  }

  renderDoctorsShowcase();
}

document.getElementById("includeNearbyToggle").addEventListener("change", () => loadDoctors());
document.getElementById("doctorSearch").addEventListener("input", () => renderDoctorsShowcase());

document.getElementById("carouselPrevBtn").addEventListener("click", () => stepSelectedDoctor(-1));
document.getElementById("carouselNextBtn").addEventListener("click", () => stepSelectedDoctor(1));

function getFilteredDoctors() {
  const q = document.getElementById("doctorSearch").value.trim().toLowerCase();
  if (!q) return state.doctors;
  return state.doctors.filter(
    (d) =>
      d.name.toLowerCase().includes(q) ||
      d.specialty.toLowerCase().includes(q) ||
      d.location.toLowerCase().includes(q)
  );
}

function stepSelectedDoctor(delta) {
  const list = getFilteredDoctors();
  if (list.length === 0) return;
  const idx = Math.max(0, list.findIndex((d) => d.id === state.selectedDoctorId));
  const nextIdx = (idx + delta + list.length) % list.length;
  selectDoctor(list[nextIdx].id);
}

function selectDoctor(docId) {
  state.selectedDoctorId = docId;
  renderDoctorsShowcase();
  const activeCard = document.querySelector(".doc-showcase-card.active");
  if (activeCard) {
    activeCard.scrollIntoView({ behavior: "smooth", inline: "center", block: "nearest" });
  }
}

function renderSpecialtyFilters(allDocs) {
  const wrap = document.getElementById("specialtyFilters");
  wrap.innerHTML = "";
  const specs = ["All", ...new Set(allDocs.map((d) => d.specialty))];
  specs.forEach((spec) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "filter-pill" + (spec === state.currentSpecialtyFilter ? " active" : "");
    btn.textContent = spec.toUpperCase();
    btn.addEventListener("click", () => loadDoctors(spec));
    wrap.appendChild(btn);
  });
}

function renderDoctorsShowcase() {
  const wrap = document.getElementById("doctorsShowcase");
  wrap.innerHTML = "";
  const list = getFilteredDoctors();

  if (list.length === 0) {
    wrap.innerHTML = `<p class="muted">No matching doctors found for your filter.</p>`;
    document.getElementById("selectedDoctorSummary").textContent = "No doctor selected";
    return;
  }

  if (!list.some((d) => d.id === state.selectedDoctorId)) {
    state.selectedDoctorId = list[0].id;
  }

  list.forEach((doc) => {
    const isActive = doc.id === state.selectedDoctorId;
    const card = document.createElement("div");
    card.className = "doc-showcase-card" + (isActive ? " active" : "");
    card.addEventListener("click", () => selectDoctor(doc.id));

    const rating = document.createElement("div");
    rating.className = "doc-rating-badge";
    rating.textContent = `★ ${doc.rating}`;

    const avatar = document.createElement("div");
    avatar.className = "doc-avatar-circle";
    avatar.textContent = doctorInitials(doc.name);

    const name = document.createElement("div");
    name.className = "doc-card-name";
    name.textContent = doc.name;

    const clinic = document.createElement("div");
    clinic.className = "doc-card-clinic";
    clinic.textContent = doc.location;

    const specTag = document.createElement("span");
    specTag.className = "doc-spec-tag";
    specTag.textContent = doc.specialty;

    const meta = document.createElement("div");
    meta.className = "doc-meta-rows";

    const row1 = document.createElement("div");
    row1.className = "doc-meta-line";
    const areaSpan = document.createElement("span");
    areaSpan.className = "area-badge";
    areaSpan.appendChild(createPinSvg("icon-svg icon-pin-sm"));
    areaSpan.appendChild(document.createTextNode(doc.area));
    const feeSpan = document.createElement("strong");
    feeSpan.textContent = `₹${doc.fee}`;
    row1.append(areaSpan, feeSpan);

    const row2 = document.createElement("div");
    row2.className = "doc-meta-line";
    const expLabel = document.createElement("span");
    expLabel.textContent = "Experience";
    const expVal = document.createElement("strong");
    expVal.textContent = doc.experience;
    row2.append(expLabel, expVal);

    meta.append(row1, row2);

    const cta = document.createElement("button");
    cta.type = "button";
    cta.className = "doc-cta-btn";
    cta.textContent = isActive ? "SELECTED — BOOK BELOW ↓" : "SELECT DOCTOR";
    cta.addEventListener("click", (e) => {
      e.stopPropagation();
      selectDoctor(doc.id);
      if (isActive) {
        document.getElementById("bookingForm").scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
    });

    card.append(rating, avatar, name, clinic, specTag, meta, cta);
    wrap.appendChild(card);
  });

  const selectedDoc = list.find((d) => d.id === state.selectedDoctorId) || list[0];
  syncSelectedDoctorForm(selectedDoc);
}

function syncSelectedDoctorForm(doc) {
  if (!doc) return;
  document.getElementById("bookDoctorId").value = String(doc.id);
  document.getElementById("selectedDoctorSummary").textContent =
    `Booking: ${doc.name} (${doc.specialty} • ${doc.area} • ₹${doc.fee})`;

  const slotSel = document.getElementById("bookSlot");
  slotSel.innerHTML = "";
  doc.slots_list.forEach((s) => {
    const opt = document.createElement("option");
    opt.value = s;
    opt.textContent = s;
    slotSel.appendChild(opt);
  });
}

async function prefillBooking(specialty, symptomsText, condition, urgency) {
  await loadDoctors(specialty);
  if (symptomsText) document.getElementById("bookSymptoms").value = symptomsText;
  document.getElementById("bookCondition").value = condition || "";
  document.getElementById("bookUrgency").value = urgency || "Low";
}

document.getElementById("bookingForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!state.patient) {
    document.getElementById("authModal").classList.remove("hidden");
    return;
  }

  const payload = {
    doctor_id: document.getElementById("bookDoctorId").value,
    patient_name: document.getElementById("bookName").value,
    patient_age: document.getElementById("bookAge").value,
    patient_phone: document.getElementById("bookPhone").value,
    appointment_date: document.getElementById("bookDate").value,
    appointment_slot: document.getElementById("bookSlot").value,
    symptoms_summary: document.getElementById("bookSymptoms").value,
    predicted_condition: document.getElementById("bookCondition").value,
    urgency_level: document.getElementById("bookUrgency").value,
  };

  const res = await fetch("/api/appointments", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) {
    alert(data.error || "Could not create appointment.");
    return;
  }

  const appt = data.appointment;
  const banner = document.getElementById("bookingSuccessCard");
  banner.classList.remove("hidden");
  banner.innerHTML = "";
  const strong = document.createElement("strong");
  strong.textContent = `Appointment Confirmed! Ticket: ${appt.ticket_code}`;
  const line = document.createElement("div");
  line.textContent = `${appt.doctor_name} (${appt.specialty}, ${appt.doctor_area}) on ${appt.appointment_date} at ${appt.appointment_slot}`;
  const printBtn = document.createElement("button");
  printBtn.type = "button";
  printBtn.className = "btn-primary btn-sm";
  printBtn.style.marginTop = "8px";
  printBtn.textContent = "Print / Save PDF Pre-Visit Report";
  printBtn.addEventListener("click", () => printReport(appt));
  banner.append(strong, line, printBtn);

  await loadAppointments();
});

// --- APPOINTMENTS & PRINT REPORT ---
async function loadAppointments() {
  if (!state.patient) {
    document.getElementById("apptCountBadge").textContent = "0";
    document.getElementById("appointmentsList").innerHTML = `<p class="muted">Please sign in to view your booked appointments.</p>`;
    return;
  }

  const res = await fetch("/api/appointments");
  const data = await res.json();
  const list = data.appointments || [];

  document.getElementById("apptCountBadge").textContent = String(
    list.filter((a) => a.status === "Confirmed").length
  );

  const wrap = document.getElementById("appointmentsList");
  wrap.innerHTML = "";
  if (list.length === 0) {
    wrap.innerHTML = `<p class="muted">No appointments booked yet. Go to <strong>Doctors</strong> to reserve a visit.</p>`;
    return;
  }

  list.forEach((appt) => {
    const card = document.createElement("div");
    card.className = "appt-card";

    const left = document.createElement("div");
    const head = document.createElement("div");
    head.style.fontWeight = "700";
    head.textContent = `${appt.ticket_code} — ${appt.patient_name} (${appt.patient_age} yrs) • ${appt.status}`;
    const sub = document.createElement("div");
    sub.className = "muted small";
    sub.style.marginBottom = "0";
    sub.textContent = `${appt.doctor_name} (${appt.specialty}, ${appt.doctor_area || "Mumbai"}) | ${appt.appointment_date} at ${appt.appointment_slot} | ${appt.location}`;
    left.append(head, sub);

    if (appt.predicted_condition || appt.symptoms_summary) {
      const notes = document.createElement("div");
      notes.className = "small";
      notes.style.marginTop = "4px";
      notes.textContent = `Triage: ${appt.predicted_condition || "General Checkup"} | Symptoms: ${appt.symptoms_summary || "N/A"}`;
      left.appendChild(notes);
    }

    const actions = document.createElement("div");
    actions.className = "appt-actions";
    const printBtn = document.createElement("button");
    printBtn.type = "button";
    printBtn.className = "btn-secondary btn-sm";
    printBtn.textContent = "Print Report";
    printBtn.addEventListener("click", () => printReport(appt));
    actions.appendChild(printBtn);

    if (appt.status === "Confirmed") {
      const cancelBtn = document.createElement("button");
      cancelBtn.type = "button";
      cancelBtn.className = "btn-danger";
      cancelBtn.textContent = "Cancel";
      cancelBtn.addEventListener("click", async () => {
        await fetch(`/api/appointments/${appt.ticket_code}/cancel`, { method: "POST" });
        await loadAppointments();
      });
      actions.appendChild(cancelBtn);
    }

    card.append(left, actions);
    wrap.appendChild(card);
  });
}

function printReport(appt) {
  const area = document.getElementById("printReportArea");
  area.innerHTML = "";

  const h1 = document.createElement("h1");
  h1.textContent = "MedAssist Mumbai — Pre-Visit Medical Summary Ticket";
  const hr = document.createElement("hr");

  const details = [
    ["Ticket Code", appt.ticket_code],
    ["Patient ID", state.patient ? state.patient.patient_id : "Guest"],
    ["Status", appt.status],
    ["Patient", `${appt.patient_name} (Age: ${appt.patient_age}, Phone: ${appt.patient_phone})`],
    ["Doctor", `${appt.doctor_name} (${appt.specialty})`],
    ["Mumbai Area & Clinic", `${appt.doctor_area || "Mumbai"} — ${appt.location}`],
    ["Schedule", `${appt.appointment_date} at ${appt.appointment_slot}`],
    ["Consultation Fee", `₹${appt.fee}`],
    ["AI Preliminary Assessment", appt.predicted_condition || "General Consultation"],
    ["Urgency Level", appt.urgency_level || "Low"],
    ["Reported Symptoms", appt.symptoms_summary || "None listed"],
  ];

  area.append(h1, hr);
  details.forEach(([label, val]) => {
    const p = document.createElement("p");
    const b = document.createElement("strong");
    b.textContent = `${label}: `;
    p.append(b, document.createTextNode(String(val)));
    area.appendChild(p);
  });

  const footer = document.createElement("p");
  footer.style.marginTop = "20px";
  footer.style.fontSize = "12px";
  footer.textContent = "Disclaimer: Generated by MedAssist for educational pre-visit triage only. Not a clinical diagnosis.";
  area.appendChild(footer);

  window.print();
}

init();
