/* Voice message recording via MediaRecorder API with graceful fallback */
window.LanApp = window.LanApp || {};

(function (ns) {
  let mediaRecorder = null;
  let audioStream = null;
  let chunks = [];
  let recordedBlob = null;
  let recordedMime = "audio/webm";
  let timerInterval = null;
  let startedAt = 0;
  let durationSeconds = 0;
  let isStarting = false;
  let cancelledWhileStarting = false;
  let previewObjectUrl = null;

  function pickSupportedMime() {
    if (typeof MediaRecorder === "undefined") return null;
    const candidates = [
      "audio/webm;codecs=opus",
      "audio/webm",
      "audio/ogg;codecs=opus",
      "audio/mp4",
    ];
    for (const mime of candidates) {
      if (MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported(mime)) {
        return mime;
      }
    }
    return "";
  }

  function formatSec(sec) {
    const m = String(Math.floor(sec / 60)).padStart(2, "0");
    const s = String(Math.floor(sec % 60)).padStart(2, "0");
    return `${m}:${s}`;
  }

  function hasPendingVoice() {
    return recordedBlob !== null;
  }

  function isRecording() {
    return mediaRecorder !== null && mediaRecorder.state === "recording";
  }

  function setVoiceUi(mode) {
    const input = document.getElementById("message-input");
    const bar = document.getElementById("voice-bar");
    const dot = document.getElementById("voice-rec-dot");
    const timer = document.getElementById("voice-timer");
    const preview = document.getElementById("voice-preview-audio");
    const stopBtn = document.getElementById("voice-stop-btn");

    if (mode === "idle") {
      input.classList.remove("hidden");
      bar.classList.add("hidden");
      preview.classList.add("hidden");
      preview.src = "";
      stopBtn.classList.remove("hidden");
      dot.classList.remove("hidden");
      timer.classList.remove("hidden");
    } else if (mode === "recording") {
      input.classList.add("hidden");
      bar.classList.remove("hidden");
      preview.classList.add("hidden");
      stopBtn.classList.remove("hidden");
      dot.classList.remove("hidden");
      timer.classList.remove("hidden");
    } else if (mode === "preview") {
      input.classList.add("hidden");
      bar.classList.remove("hidden");
      preview.classList.remove("hidden");
      stopBtn.classList.add("hidden");
      dot.classList.add("hidden");
      timer.classList.add("hidden");
    }
  }

  function reset() {
    if (isStarting) cancelledWhileStarting = true;
    if (timerInterval) {
      clearInterval(timerInterval);
      timerInterval = null;
    }
    if (mediaRecorder) {
      mediaRecorder.ondataavailable = null;
      mediaRecorder.onstop = null;
      if (mediaRecorder.state !== "inactive") {
        try {
          mediaRecorder.stop();
        } catch (_) {}
      }
      mediaRecorder = null;
    }
    if (audioStream) {
      audioStream.getTracks().forEach((t) => t.stop());
      audioStream = null;
    }
    if (previewObjectUrl) {
      URL.revokeObjectURL(previewObjectUrl);
      previewObjectUrl = null;
    }
    chunks = [];
    recordedBlob = null;
    durationSeconds = 0;
    setVoiceUi("idle");
  }

  async function startRecording() {
    if (isRecording() || isStarting) return;
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || typeof MediaRecorder === "undefined") {
      ns.notify.toast(
        "Voice recording is unavailable in this browser context (HTTPS or microphone permission required).",
        "error",
        4500
      );
      return;
    }

    isStarting = true;
    cancelledWhileStarting = false;
    try {
      let stream;
      try {
        stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      } catch (err) {
        ns.notify.toast(
          "Microphone access denied or blocked on non-HTTPS LAN origin. You can still attach audio files.",
          "error",
          4500
        );
        return;
      }

      if (cancelledWhileStarting) {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      audioStream = stream;

      const mime = pickSupportedMime();
      recordedMime = mime || "audio/webm";
      chunks = [];
      recordedBlob = null;

      try {
        try {
          mediaRecorder = mime ? new MediaRecorder(audioStream, { mimeType: mime }) : new MediaRecorder(audioStream);
        } catch (_) {
          mediaRecorder = new MediaRecorder(audioStream);
        }
      } catch (recErr) {
        ns.notify.toast(recErr?.message || "Unable to initialize audio recorder in this browser.", "error", 4500);
        reset();
        return;
      }

      mediaRecorder.ondataavailable = (evt) => {
        if (evt.data && evt.data.size > 0) chunks.push(evt.data);
      };

      mediaRecorder.onstop = () => {
        if (timerInterval) {
          clearInterval(timerInterval);
          timerInterval = null;
        }
        if (audioStream) {
          audioStream.getTracks().forEach((t) => t.stop());
          audioStream = null;
        }
        if (chunks.length > 0) {
          const finalMime = (mediaRecorder && mediaRecorder.mimeType) || recordedMime || "audio/webm";
          recordedBlob = new Blob(chunks, { type: finalMime });
          if (previewObjectUrl) URL.revokeObjectURL(previewObjectUrl);
          previewObjectUrl = URL.createObjectURL(recordedBlob);
          const preview = document.getElementById("voice-preview-audio");
          if (preview) preview.src = previewObjectUrl;
          setVoiceUi("preview");
        } else {
          reset();
        }
      };

      startedAt = Date.now();
      durationSeconds = 0;
      document.getElementById("voice-timer").textContent = "00:00";
      setVoiceUi("recording");
      mediaRecorder.start(250);

      timerInterval = setInterval(() => {
        durationSeconds = (Date.now() - startedAt) / 1000;
        document.getElementById("voice-timer").textContent = formatSec(durationSeconds);
      }, 250);
    } finally {
      isStarting = false;
    }
  }

  function stopRecording() {
    if (isRecording()) {
      durationSeconds = Math.max(0.5, (Date.now() - startedAt) / 1000);
      mediaRecorder.stop();
    }
  }

  async function uploadAndConsumeVoice(conversationId) {
    if (!recordedBlob) return null;
    const ext = recordedBlob.type.includes("ogg") ? ".ogg" : recordedBlob.type.includes("mp4") ? ".m4a" : ".webm";
    const file = new File([recordedBlob], `voice-note${ext}`, { type: recordedBlob.type || "audio/webm" });
    const uploaded = await ns.attachments.uploadFile(
      file,
      conversationId,
      "voice",
      Math.round(durationSeconds * 10) / 10
    );
    reset();
    return uploaded;
  }

  function bindControls() {
    const voiceBtn = document.getElementById("voice-btn");
    const stopBtn = document.getElementById("voice-stop-btn");
    const cancelBtn = document.getElementById("voice-cancel-btn");
    if (voiceBtn) voiceBtn.addEventListener("click", startRecording);
    if (stopBtn) stopBtn.addEventListener("click", stopRecording);
    if (cancelBtn) cancelBtn.addEventListener("click", reset);
  }

  ns.voice = {
    bindControls,
    hasPendingVoice,
    isRecording,
    stopRecording,
    uploadAndConsumeVoice,
    reset,
  };
})(window.LanApp);
