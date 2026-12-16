const form = document.querySelector("#transcription");
const language = document.querySelector("#language");
const submit = document.querySelector("#submit");
const status = document.querySelector("#status");
const transcript = document.querySelector("#transcript");
const limit = document.querySelector("#limit");
const names = new Intl.DisplayNames(["en"], { type: "language" });
let model;

async function loadModel() {
  try {
    const response = await fetch("/v1/models");
    if (!response.ok) throw new Error();
    ({ data: [model] } = await response.json());
    const labels = model.languages.map((code) => code === "auto" ? "Detect automatically" : names.of(code));
    language.replaceChildren(...model.languages.map((code, i) => new Option(labels[i], code)));
    language.disabled = model.language_selection === false;
    if (language.disabled) {
      const label = new Intl.ListFormat("en").format(labels);
      language.replaceChildren(new Option(label));
    }
    limit.textContent = `Upload a 16-bit PCM WAV up to ${model.max_seconds} seconds.`;
    submit.disabled = false;
    status.textContent = "Your transcript will appear here.";
  } catch {
    status.textContent = "Could not load the transcription model. Reload to try again.";
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (submit.disabled) return;
  submit.disabled = true;
  transcript.hidden = true;
  status.textContent = "Transcribing audio…";
  try {
    const fields = new FormData(form);
    fields.set("model", model.id);
    const response = await fetch("/v1/audio/transcriptions", { method: "POST", body: fields });
    const result = await response.json();
    if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : "Transcription failed.");
    transcript.textContent = result.text;
    transcript.hidden = !result.text;
    status.textContent = result.text ? "Transcription ready." : "No speech recognized.";
  } catch (error) {
    status.textContent = error.message;
  } finally {
    submit.disabled = false;
  }
});

loadModel();
