const state = {
  symptoms: [],
  selectedSymptoms: new Set(),
  doctors: [],
  chatContextSymptoms: [],
  lastPrediction: null,
};

// Navigation tabs
document.querySelectorAll(".nav-btn").forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab));
});

function switchTab(tabName) {
  document.querySelectorAll(".nav-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === tabName);
  });
  document.querySelectorAll(".tab-panel").forEach((p) => {
    p.classList.toggle("active", p.id === `tab-${tabName}`);
  });
  window.scrollTo({ top: 0, behavior: "smooth" });
}

// Initialize app data
async function init() {
  const today = new Date().toISOString().split("T")[0];
  document.getElementById("bookDate").value = today;
  document.getElementById("bookDate").min = today;

  const [symRes, docRes] = await Promise.all([
    fetch("/api/symptoms").then((r) => r.json()),
    fetch("/api/doctors").then((r) => r.json()),
  ]);

  state.symptoms = symRes.symptoms || [];
  state.doctors = docRes.doctors || [];

  renderSymptoms();
  renderSpecialtyFilters();
  renderDoctors("All");
  populateDoctorDropdown();
  await loadAppointments();
  initWelcomeChat();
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

document.getElementById("symptomSearch").addEventListener("input", (e) => {
  renderSymptoms(e.target.value);
});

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
    body: JSON.stringify({ symptoms: Array.from(state.selectedSymptoms) }),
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

  const precList = document.getElementById("precautionsList");
  precList.innerHTML = "";
  data.precautions.forEach((p) => {
    const li = document.createElement("li");
    li.textContent = p;
    precList.appendChild(li);
  });
}

document.getElementById("bookFromPredictionBtn").addEventListener("click", () => {
  if (!state.lastPrediction) return;
  prefillBooking(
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
    "Hello! I'm MedAssist, your AI triage assistant. Tell me how you're feeling (e.g., 'I have a throbbing headache and nausea') and I'll guide you to the right specialist."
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
    btn.addEventListener("click", () => {
      const symText = (extra.detected_symptoms || []).map((s) => s.replaceAll("_", " ")).join(", ");
      prefillBooking(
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

// --- DOCTORS & BOOKING ---
function renderSpecialtyFilters() {
  const wrap = document.getElementById("specialtyFilters");
  wrap.innerHTML = "";
  const specs = ["All", ...new Set(state.doctors.map((d) => d.specialty))];
  specs.forEach((spec) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "filter-pill" + (spec === "All" ? " active" : "");
    btn.textContent = spec;
    btn.addEventListener("click", () => {
      wrap.querySelectorAll(".filter-pill").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      renderDoctors(spec);
    });
    wrap.appendChild(btn);
  });
}

function renderDoctors(specialty) {
  const wrap = document.getElementById("doctorsList");
  wrap.innerHTML = "";
  const list =
    specialty === "All"
      ? state.doctors
      : state.doctors.filter((d) => d.specialty === specialty);

  list.forEach((doc) => {
    const card = document.createElement("div");
    card.className = "doctor-card";

    const info = document.createElement("div");
    const title = document.createElement("div");
    title.className = "doctor-name";
    title.textContent = `${doc.name} (${doc.specialty})`;
    const meta = document.createElement("div");
    meta.className = "doctor-meta";
    meta.textContent = `${doc.experience} exp • ★ ${doc.rating} • ₹${doc.fee} • ${doc.location}`;
    info.append(title, meta);

    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn-secondary btn-sm";
    btn.textContent = "Select";
    btn.addEventListener("click", () => {
      document.getElementById("bookDoctorId").value = String(doc.id);
      updateSlotOptions(doc.id);
    });

    card.append(info, btn);
    wrap.appendChild(card);
  });
}

function populateDoctorDropdown() {
  const sel = document.getElementById("bookDoctorId");
  sel.innerHTML = "";
  state.doctors.forEach((d) => {
    const opt = document.createElement("option");
    opt.value = String(d.id);
    opt.textContent = `${d.name} — ${d.specialty} (₹${d.fee})`;
    sel.appendChild(opt);
  });
  if (state.doctors.length > 0) {
    updateSlotOptions(state.doctors[0].id);
  }
  sel.addEventListener("change", (e) => updateSlotOptions(Number(e.target.value)));
}

function updateSlotOptions(doctorId) {
  const doc = state.doctors.find((d) => d.id === Number(doctorId));
  const slotSel = document.getElementById("bookSlot");
  slotSel.innerHTML = "";
  if (!doc) return;
  doc.slots_list.forEach((s) => {
    const opt = document.createElement("option");
    opt.value = s;
    opt.textContent = s;
    slotSel.appendChild(opt);
  });
}

function prefillBooking(specialty, symptomsText, condition, urgency) {
  const match = state.doctors.find((d) => d.specialty === specialty);
  if (match) {
    document.getElementById("bookDoctorId").value = String(match.id);
    updateSlotOptions(match.id);
  }
  if (symptomsText) document.getElementById("bookSymptoms").value = symptomsText;
  document.getElementById("bookCondition").value = condition || "";
  document.getElementById("bookUrgency").value = urgency || "Low";
}

document.getElementById("bookingForm").addEventListener("submit", async (e) => {
  e.preventDefault();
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
  line.textContent = `${appt.doctor_name} (${appt.specialty}) on ${appt.appointment_date} at ${appt.appointment_slot}`;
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
  const res = await fetch("/api/appointments");
  const data = await res.json();
  const list = data.appointments || [];

  document.getElementById("apptCountBadge").textContent = String(
    list.filter((a) => a.status === "Confirmed").length
  );

  const wrap = document.getElementById("appointmentsList");
  wrap.innerHTML = "";
  if (list.length === 0) {
    wrap.innerHTML = `<p class="muted">No appointments booked yet. Go to <strong>Doctors &amp; Booking</strong> to reserve a visit.</p>`;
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
    sub.textContent = `${appt.doctor_name} (${appt.specialty}) | ${appt.appointment_date} at ${appt.appointment_slot} | ${appt.location}`;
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
  h1.textContent = "MedAssist — Pre-Visit Medical Summary Ticket";
  const hr = document.createElement("hr");

  const details = [
    ["Ticket Code", appt.ticket_code],
    ["Status", appt.status],
    ["Patient", `${appt.patient_name} (Age: ${appt.patient_age}, Phone: ${appt.patient_phone})`],
    ["Doctor", `${appt.doctor_name} (${appt.specialty})`],
    ["Clinic Location", appt.location],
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
