"use strict";

const byId = (id) => document.getElementById(id);
const form = byId("compose");
const status = byId("status");
const voteStatus = byId("vote-status");
const playButton = byId("play");
const dropdowns = [byId("compare-a"), byId("compare-b")];
const voteButtons = Array.from(document.querySelectorAll("[data-vote]"));
const historyTray = byId("history");
const colors = ["--track-one", "--track-two", "--track-three", "--track-four"];
const pitchNames = ["C", "C♯", "D", "D♯", "E", "F", "F♯", "G", "G♯", "A", "A♯", "B"];

let active = null;
let selected = 1;
let saved = [];
let ppq = 480;
let busy = false;
let audio = null;
let playback = null;

async function api(path, body) {
  const response = await fetch(path, body === undefined ? {} : {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "Studio request failed.");
  return result;
}

function message(element, text = "", error = false) {
  element.textContent = text;
  element.classList.toggle("error", error);
}

function el(tag, className = "", text = "") {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text) element.textContent = text;
  return element;
}

function choice(select, value, text = value) {
  const option = el("option", "", text);
  option.value = value;
  select.append(option);
}

function title(text) {
  return text ? text[0].toUpperCase() + text.slice(1) : "";
}

function describe(request) {
  return `${request.tonic} ${title(request.scale)} · ${request.bpm} BPM · ${request.bars} bars`;
}

function renderHistory() {
  historyTray.replaceChildren();
  byId("history-empty").hidden = saved.length > 0;
  for (const entry of saved) {
    const button = el("button");
    button.type = "button";
    button.disabled = busy;
    button.setAttribute("aria-current", String(entry.batch === active?.batch));
    button.append(el("strong", "", entry.request.instruments.map(title).join(" + ")));
    button.append(el("small", "", describe(entry.request)));
    button.addEventListener("click", () => perform(async () => {
      setBatch(await api(`/api/batches/${entry.batch}`));
      message(status, "Loaded from your library.");
    }));
    historyTray.append(button);
  }
}

function renderRoll(candidate) {
  const wrap = byId("roll-wrap");
  const roll = byId("roll");
  const ruler = byId("ruler");
  const legend = byId("legend");
  const score = candidate?.score;
  const bars = score?.bars || 4;
  const pitches = score?.tracks.flatMap((track) => track.notes.map((note) => note.pitch)) || [60, 72];
  const high = Math.min(127, Math.max(...pitches) + 2);
  const low = Math.max(0, Math.min(...pitches) - 2);
  const rows = high - low + 1;
  wrap.style.setProperty("--bars", bars);
  wrap.style.setProperty("--rows", rows);
  roll.setAttribute("aria-label", score
    ? `Piano roll of variation ${candidate.number}, ${describe(score)}`
    : "Empty piano roll");
  const keys = el("div", "keys");
  for (let pitch = high; pitch >= low; pitch--) {
    const label = pitchNames[pitch % 12];
    keys.append(el("span", label.includes("♯") ? "black" : "",
      pitch % 12 === 0 || pitch === high || pitch === low
        ? `${label}${Math.floor(pitch / 12) - 1}` : ""));
  }

  ruler.replaceChildren(...Array.from({ length: bars }, (_, index) => el("span", "", index + 1)));
  const area = el("div", "note-area");
  const playhead = el("div", "playhead");
  playhead.id = "playhead";
  playhead.hidden = true;
  legend.replaceChildren();
  score?.tracks.forEach((track, index) => {
    const color = `var(${colors[index]})`;
    const ticks = bars * 4 * ppq;
    for (const note of track.notes) {
      const block = el("span", "note");
      block.style.setProperty("--track-color", color);
      block.style.left = `${100 * note.start / ticks}%`;
      block.style.width = `${100 * (note.end - note.start) / ticks}%`;
      block.style.top = `${100 * (high - note.pitch) / rows}%`;
      area.append(block);
    }
    const item = el("span", "", title(track.instrument));
    const swatch = el("i");
    swatch.style.setProperty("--track-color", color);
    item.prepend(swatch);
    legend.append(item);
  });
  area.append(playhead);
  roll.replaceChildren(keys, area);
}

function candidate(number) {
  return active?.candidates.find((item) => item.number === number);
}

function renderCandidates() {
  const takes = byId("takes");
  takes.replaceChildren();
  const order = active?.ranking.candidates.length
    ? active.ranking.candidates.map((item) => item.candidate)
    : active?.candidates.map((item) => item.number) || [];
  for (const number of order) {
    const item = candidate(number);
    const take = el("button", "take");
    take.type = "button";
    take.setAttribute("aria-pressed", String(number === selected));
    take.append(el("strong", "", `Variation ${number}`));
    take.append(el("small", "", `Seed ${item.seed}`));
    take.addEventListener("click", () => select(number));
    takes.append(take);
  }
  const votes = active?.ranking.feedback.decisive || 0;
  byId("ranking-info").textContent = !active ? "0 candidates"
    : !active.batch ? `${order.length} preview variations`
    : votes ? `Ranked · ${votes} decisive ${votes === 1 ? "vote" : "votes"}`
    : `${order.length} candidates`;
}

function syncButtons() {
  byId("generate").disabled = busy;
  byId("new").disabled = busy;
  byId("download").disabled = !active?.batch || !candidate(selected);
  playButton.disabled = !candidate(selected);
  const pairAvailable = (active?.candidates.length || 0) >= 2;
  dropdowns.forEach((dropdown) => { dropdown.disabled = !pairAvailable || busy; });
  byId("listen-a").disabled = !pairAvailable;
  byId("listen-b").disabled = !pairAvailable;
  for (const button of voteButtons) {
    button.disabled = busy || !active?.batch || !pairAvailable
      || dropdowns[0].value === dropdowns[1].value;
  }
}

function select(number) {
  const item = candidate(number);
  if (!item) return;
  stop();
  selected = number;
  byId("score-meta").textContent = describe(item.score);
  renderRoll(item);
  renderCandidates();
  syncButtons();
}

function setBatch(batch, preserve = false) {
  stop();
  const previous = dropdowns.map((dropdown) => dropdown.value);
  active = batch;
  dropdowns.forEach((dropdown, index) => {
    dropdown.replaceChildren();
    for (const item of batch.candidates) choice(dropdown, item.number, `Variation ${item.number}`);
    dropdown.selectedIndex = index;
    if (preserve && previous[index]) dropdown.value = previous[index];
  });
  const highest = batch.ranking.candidates[0]?.candidate || batch.candidates[0]?.number;
  select(preserve && candidate(selected) ? selected : highest);
  renderHistory();
  if (!preserve) message(voteStatus, batch.batch ? "" : "Generate a set to save it and vote.");
}

function clearBatch() {
  stop();
  active = null;
  byId("score-meta").textContent = "Generate a composition to begin";
  dropdowns.forEach((dropdown) => dropdown.replaceChildren());
  renderRoll(null);
  renderCandidates();
  renderHistory();
  syncButtons();
}

async function perform(action, reporter = status) {
  if (busy) return;
  busy = true;
  syncButtons();
  renderHistory();
  try {
    await action();
  } catch (error) {
    message(reporter, error.message, true);
  } finally {
    busy = false;
    syncButtons();
    renderHistory();
  }
}

function updateInstrumentSummary() {
  const count = document.querySelectorAll("#instruments input:checked").length;
  byId("instrument-summary").textContent = count ? `${count} selected` : "From prompt";
}

function stop() {
  if (playback) {
    cancelAnimationFrame(playback.frame);
    playback.gain.disconnect();
    for (const voice of playback.voices) {
      voice.stop();
      voice.disconnect();
    }
    playback = null;
  }
  const head = byId("playhead");
  if (head) head.hidden = true;
  playButton.textContent = "▶";
  playButton.setAttribute("aria-label", "Play preview");
}

async function play(number) {
  if (!candidate(number)) return;
  if (playback?.number === number) {
    stop();
    return;
  }
  select(number);
  const score = candidate(number).score;
  try {
    audio ||= new AudioContext();
    await audio.resume();
    if (selected !== number || candidate(number)?.score !== score) return;
    stop();
    const gain = audio.createGain();
    gain.gain.value = 0.26;
    gain.connect(audio.destination);
    const state = { gain, voices: [], number };
    playback = state;
    const start = audio.currentTime + 0.05;
    const secondsPerTick = 60 / (score.bpm * ppq);
    const duration = score.bars * 4 * ppq * secondsPerTick;
    const waves = { piano: "triangle", "electric piano": "sine", violin: "triangle",
      bass: "sine", flute: "sine", cello: "triangle", guitar: "triangle" };
    score.tracks.forEach((track, trackIndex) => {
      for (const note of track.notes) {
        const begins = start + note.start * secondsPerTick;
        const ends = start + note.end * secondsPerTick;
        const oscillator = audio.createOscillator();
        const envelope = audio.createGain();
        const level = (note.velocity / 127) * (trackIndex === 0 ? 0.38 : 0.15);
        oscillator.type = waves[track.instrument] || "sine";
        oscillator.frequency.value = 440 * 2 ** ((note.pitch - 69) / 12);
        envelope.gain.setValueAtTime(0.0001, begins);
        envelope.gain.linearRampToValueAtTime(level, begins + Math.min(0.025, (ends - begins) / 2));
        envelope.gain.exponentialRampToValueAtTime(level * 0.5, ends);
        envelope.gain.exponentialRampToValueAtTime(0.0001, ends + 0.08);
        oscillator.connect(envelope);
        envelope.connect(gain);
        oscillator.start(begins);
        oscillator.stop(ends + 0.085);
        oscillator.addEventListener("ended", () => envelope.disconnect(), { once: true });
        state.voices.push(oscillator);
      }
    });
    const head = byId("playhead");
    head.hidden = false;
    playButton.textContent = "■";
    playButton.setAttribute("aria-label", "Stop preview");
    function tick() {
      if (playback !== state) return;
      const elapsed = audio.currentTime - start;
      if (elapsed > duration + 0.09) {
        stop();
        return;
      }
      head.style.left = `${Math.max(0, Math.min(100, elapsed / duration * 100))}%`;
      state.frame = requestAnimationFrame(tick);
    }
    tick();
  } catch (error) {
    stop();
    message(status, `Audio preview: ${error.message}`, true);
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  perform(async () => {
    message(status, "Generating variations…");
    const requested = {
      prompt: byId("prompt").value,
      seed: byId("seed").value || "0",
      instruments: Array.from(document.querySelectorAll("#instruments input:checked"))
        .map((element) => element.value),
    };
    for (const field of ["bpm", "bars", "tonic", "scale"]) {
      const value = byId(field).value;
      if (value) requested[field] = field === "bpm" || field === "bars" ? Number(value) : value;
    }
    const batch = await api("/api/generate", requested);
    setBatch(batch);
    saved = await api("/api/history");
    message(status, "Four variations saved.");
  });
});

byId("new").addEventListener("click", () => {
  form.reset();
  byId("prompt").value = "";
  updateInstrumentSummary();
  clearBatch();
  message(status);
  message(voteStatus);
  byId("prompt").focus();
});
byId("download").addEventListener("click", () => {
  if (!active?.batch) return;
  const link = el("a");
  link.href = `/api/batches/${active.batch}/midi/${selected}`;
  link.download = "";
  link.click();
});
playButton.addEventListener("click", () => play(selected));
dropdowns.forEach((element) => element.addEventListener("change", syncButtons));
["listen-a", "listen-b"].forEach((id, index) => {
  byId(id).addEventListener("click", () => play(Number(dropdowns[index].value)));
});
voteButtons.forEach((button) => button.addEventListener("click", () => perform(async () => {
  const result = await api("/api/vote", {
    batch: active.batch, a: Number(dropdowns[0].value), b: Number(dropdowns[1].value),
    outcome: button.dataset.vote,
  });
  setBatch(result, true);
  message(voteStatus, result.recorded ? "Feedback saved." : "Feedback already saved.");
}, voteStatus)));

perform(async () => {
  const config = await api("/api/config");
  ppq = config.ppq;
  for (const value of [4, 5, 6, 7, 8]) choice(byId("bars"), value, `${value} bars`);
  for (const value of config.keys) choice(byId("tonic"), value);
  for (const value of config.scales) choice(byId("scale"), value, title(value));
  for (const value of config.instruments) {
    const label = el("label");
    const input = el("input");
    input.type = "checkbox";
    input.value = value;
    input.addEventListener("change", updateInstrumentSummary);
    label.append(input, title(value));
    byId("instruments").append(label);
  }
  saved = await api("/api/history");
  setBatch(await api(saved.length ? `/api/batches/${saved[0].batch}` : "/api/demo"));
});
