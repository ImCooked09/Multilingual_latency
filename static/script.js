let mediaRecorder, chunks = [], recordedBlob = null;

const recordBtn = document.getElementById("recordBtn");
const stopBtn = document.getElementById("stopBtn");
const confirmBtn = document.getElementById("confirmBtn");
const retryBtn = document.getElementById("retryBtn");
const preview = document.getElementById("preview");
const audioPreview = document.getElementById("audioPreview");
const overlay = document.getElementById("loadingOverlay");

const statusEl = document.getElementById("status");
const recognizedEl = document.getElementById("recognized");
const latencyEl = document.getElementById("latency");

recordBtn.onclick = startRecording;
stopBtn.onclick = stopRecording;
document.getElementById("confirmBtn")?.addEventListener("click", confirmUpload);
document.getElementById("retryBtn")?.addEventListener("click", retryRecording);

async function startRecording() {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    mediaRecorder = new MediaRecorder(stream);
    chunks = [];

    recordBtn.disabled = true;
    stopBtn.disabled = false;
    preview.classList.add("hidden");
    statusEl.textContent = "Status: Recording (10 seconds)...";

    mediaRecorder.ondataavailable = e => chunks.push(e.data);
    mediaRecorder.onstop = () => {
      recordedBlob = new Blob(chunks, { type: "audio/webm" });
      audioPreview.src = URL.createObjectURL(recordedBlob);
      preview.classList.remove("hidden");
      stopBtn.disabled = true;
      statusEl.textContent = "Status: Recorded (Preview ready)";
    };

    mediaRecorder.start();
    setTimeout(() => {
      if (mediaRecorder.state === "recording") mediaRecorder.stop();
    }, 10000); // ⏱ 10 seconds
  } catch (err) {
    alert("Could not access microphone. Allow mic and retry.");
  }
}

function stopRecording() {
  if (mediaRecorder && mediaRecorder.state === "recording") {
    mediaRecorder.stop();
    stopBtn.disabled = true;
    statusEl.textContent = "Status: Stopping...";
  }
}

function retryRecording() {
  preview.classList.add("hidden");
  recordBtn.disabled = false;
  recordedBlob = null;
  statusEl.textContent = "Status: Ready to re-record.";
}

async function confirmUpload() {
  if (!recordedBlob) return alert("No recording found!");

  const name = document.getElementById("name").value.trim();
  const age = document.getElementById("age").value;
  const language = document.getElementById("language").value;
  const commandType = document.getElementById("command_type").value;
  const modelChoice = document.getElementById("model_choice").value;
  const consent = document.getElementById("consent").checked;

  if (!name || !age || !consent) {
    alert("Please fill all fields and give consent.");
    return;
  }

  const fd = new FormData();
  fd.append("audio_data", recordedBlob, "recording.webm");
  fd.append("name", name);
  fd.append("age", age);
  fd.append("language", language);
  fd.append("command_type", commandType);
  fd.append("model_choice", modelChoice);
  fd.append("consent", consent ? "yes" : "no");

  overlay.classList.remove("hidden");
  statusEl.textContent = "Status: Uploading...";

  try {
    const res = await fetch("/upload", { method: "POST", body: fd });
    const data = await res.json();
    recognizedEl.textContent = "Recognized: " + (data.text || "—");
    latencyEl.textContent = "Latency: " + data.latency + " ms";
    statusEl.textContent = "Status: Completed (" + data.timestamp + ")";
  } catch (err) {
    alert("Upload failed.");
  } finally {
    overlay.classList.add("hidden");
    recordBtn.disabled = false;
  }
}
