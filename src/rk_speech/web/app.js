const form = document.querySelector("#speech");
const text = document.querySelector("#text");
const count = document.querySelector("#count");
const voice = document.querySelector("#voice");
const speaker = document.querySelector("#speaker");
const speakerField = document.querySelector("#speaker-field");
const speed = document.querySelector("#speed");
const generate = document.querySelector("#generate");
const status = document.querySelector("#status");
const result = document.querySelector("#result");
const audio = document.querySelector("#audio");
const download = document.querySelector("#download");
const curl = document.querySelector("#curl");
const copy = document.querySelector("#copy");
const copyStatus = document.querySelector("#copy-status");
const scripts = {
  en: "Hello from RK Speech. This speech was generated on a Rockchip device.",
  zh: "你好，这段语音是在瑞芯微设备上生成的。",
  es: "Hola desde RK Speech. Esta voz se generó en un dispositivo Rockchip.",
  fr: "Bonjour de RK Speech. Cette voix a été générée sur un appareil Rockchip.",
  nan: "Lí hó, góa sī Tâi-oân lâng.",
};

let audioUrl;
let voices = [];
let model;
let lastSample = "";

function updateCount() {
  count.textContent = `${text.value.length} / ${text.maxLength}`;
}

function showStatus(message, error = false) {
  status.textContent = message;
  status.classList.toggle("error", error);
}

function updateSample() {
  const selected = voices.find((entry) => entry.id === voice.value);
  if (!selected) return;
  text.maxLength = selected.max_input_length;
  const sample = scripts[selected.language.split("-")[0]] || "Hello from RK Speech.";
  if (!text.value || text.value === lastSample) text.value = sample;
  lastSample = sample;
  const speakers = selected.speakers || [];
  speaker.replaceChildren(...speakers.map((item) => new Option(item.name, item.id)));
  speakerField.hidden = !speakers.length;
  speakerField.parentElement.classList.toggle("has-speakers", Boolean(speakers.length));
  updateCount();
  updateCurl(sample);
}

function updateCurl(sample = text.value) {
  const body = { model, voice: voice.value, input: sample };
  if (!speakerField.hidden) body.speaker_id = Number(speaker.value);
  const payload = JSON.stringify(body).replaceAll("'", "'\\''");
  curl.textContent = [
    `curl ${location.origin}/v1/audio/speech`,
    "  -H 'Content-Type: application/json'",
    `  -d '${payload}'`,
    "  --output speech.wav",
  ].join(" \\" + "\n");
  if (navigator.clipboard?.writeText) copy.hidden = false;
}

async function loadVoices() {
  try {
    const response = await fetch("/v1/audio/voices");
    if (!response.ok) throw new Error("The service could not load voices. Reload to try again.");
    const catalog = await response.json();
    ({ model, voices } = catalog);
    document.querySelector("#processor").textContent = catalog.processor;
    if (!voices.length) throw new Error("This image has no installed voices.");
    voice.replaceChildren(...voices.map((entry) => new Option(
      `${entry.name} · ${entry.language_name}`, entry.id,
    )));
    voice.disabled = false;
    generate.disabled = false;
    updateSample();
    showStatus("Your generated speech will appear here.");
  } catch (error) {
    voice.options[0].text = "Voices unavailable";
    showStatus(error.message, true);
  }
}

text.addEventListener("input", () => {
  updateCount();
  if (model) updateCurl();
});
voice.addEventListener("change", updateSample);
speaker.addEventListener("change", () => updateCurl());
copy.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(curl.textContent);
    copyStatus.textContent = "Copied.";
  } catch {
    copyStatus.textContent = "Select the example to copy it.";
  }
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (generate.disabled) return;
  if (!text.value.trim()) {
    showStatus("Enter the words you want to hear.", true);
    text.focus();
    return;
  }

  generate.disabled = true;
  result.hidden = true;
  if (audioUrl) {
    audio.removeAttribute("src");
    audio.load();
    URL.revokeObjectURL(audioUrl);
    audioUrl = undefined;
  }
  showStatus("Generating speech…");
  try {
    const response = await fetch("/v1/audio/speech", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        model, voice: voice.value, input: text.value, speed: Number(speed.value),
        ...(!speakerField.hidden && { speaker_id: Number(speaker.value) }),
      }),
    });
    if (!response.ok) {
      const problem = await response.json().catch(() => ({}));
      const message = typeof problem.detail === "string" ? problem.detail : "Check the script and try again.";
      throw new Error(response.status === 503 ? "The service is busy. Try again shortly." : message);
    }
    audioUrl = URL.createObjectURL(await response.blob());
    audio.src = audioUrl;
    download.href = audioUrl;
    result.hidden = false;
    showStatus("Speech ready.");
  } catch (error) {
    showStatus(error.message, true);
  } finally {
    generate.disabled = false;
  }
});

loadVoices();
