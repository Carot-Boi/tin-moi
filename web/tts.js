/* Đọc tiếng Việt bằng Web Speech API của trình duyệt.
 * - Chia văn bản thành câu ngắn (tránh lỗi trình duyệt tự dừng khi đọc câu dài).
 * - Hàng đợi nhiều tin: đọc liên tục, tin trước/sau, tạm dừng/tiếp tục.
 * - Tạm dừng = huỷ câu đang đọc và nhớ vị trí (pause() gốc chạy không ổn định trên Android).
 */
(function () {
  const synth = window.speechSynthesis;
  const LS = { voice: "tm.voice", rate: "tm.rate" };

  function splitText(text, max = 180) {
    const sentences = text.replace(/\s+/g, " ").match(/[^.!?。！？;:]+[.!?。！？;:]*\s*/g) || [text];
    const chunks = [];
    for (let s of sentences) {
      s = s.trim();
      if (!s) continue;
      while (s.length > max) {
        let cut = s.lastIndexOf(",", max);
        if (cut < max * 0.4) cut = s.lastIndexOf(" ", max);
        if (cut <= 0) cut = max;
        chunks.push(s.slice(0, cut + 1).trim());
        s = s.slice(cut + 1).trim();
      }
      if (s) chunks.push(s);
    }
    return chunks;
  }

  const TTS = {
    supported: !!synth,
    voices: [],
    voice: null,
    rate: parseFloat(localStorage.getItem(LS.rate)) || 1.0,
    queue: [],        // [{id, title, text}]
    idx: -1,
    chunks: [],
    chunkIdx: 0,
    state: "idle",    // idle | playing | paused
    gen: 0,           // tăng mỗi lần huỷ để bỏ qua sự kiện của câu cũ
    listeners: [],

    onChange(fn) { this.listeners.push(fn); },
    emit() { this.listeners.forEach((fn) => fn(this)); },

    loadVoices() {
      if (!synth) return;
      const all = synth.getVoices();
      // Ưu tiên giọng tự nhiên: HoaiMy (giống podcast, có trong trình duyệt Edge) → giọng "Natural"/"Online" → Google → còn lại
      const score = (v) => {
        const n = v.name.toLowerCase();
        return (/hoaimy|hoài my/.test(n) ? 4 : 0) + (/natural|online|neural/.test(n) ? 2 : 0) + (/google/.test(n) ? 1 : 0);
      };
      this.voices = all
        .filter((v) => v.lang && v.lang.toLowerCase().replace("_", "-").startsWith("vi"))
        .sort((a, b) => score(b) - score(a));
      const saved = localStorage.getItem(LS.voice);
      this.voice = this.voices.find((v) => v.voiceURI === saved) || this.voices[0] || null;
      this.emit();
    },

    setVoice(uri) {
      this.voice = this.voices.find((v) => v.voiceURI === uri) || this.voice;
      if (this.voice) localStorage.setItem(LS.voice, this.voice.voiceURI);
    },

    setRate(r) {
      this.rate = r;
      localStorage.setItem(LS.rate, String(r));
    },

    current() { return this.queue[this.idx] || null; },

    playList(items, start = 0) {
      if (!synth) return;
      this.queue = items;
      this.startItem(start);
    },

    startItem(i) {
      if (i < 0 || i >= this.queue.length) return this.stop();
      this.idx = i;
      const it = this.queue[i];
      this.chunks = splitText(it.text);
      this.chunkIdx = 0;
      this.speakChunk();
    },

    speakChunk() {
      synth.cancel();
      const gen = ++this.gen;
      if (this.chunkIdx >= this.chunks.length) {
        // hết tin này → sang tin tiếp theo sau một nhịp nghỉ
        this.state = "playing";
        this.emit();
        setTimeout(() => { if (gen === this.gen) this.startItem(this.idx + 1); }, 600);
        return;
      }
      const u = new SpeechSynthesisUtterance(this.chunks[this.chunkIdx]);
      u.lang = "vi-VN";
      if (this.voice) u.voice = this.voice;
      u.rate = this.rate;
      u.onend = () => {
        if (gen !== this.gen || this.state !== "playing") return;
        this.chunkIdx++;
        this.speakChunk();
      };
      u.onerror = (e) => {
        if (gen !== this.gen) return;
        if (e.error === "interrupted" || e.error === "canceled") return;
        console.warn("TTS lỗi:", e.error);
        this.chunkIdx++;
        this.speakChunk();
      };
      this.state = "playing";
      // Một số trình duyệt cần một nhịp sau cancel() mới đọc được
      setTimeout(() => { if (gen === this.gen) synth.speak(u); }, 50);
      this.emit();
    },

    pause() {
      if (this.state !== "playing") return;
      this.gen++;
      synth.cancel();
      this.state = "paused";
      this.emit();
    },

    resume() {
      if (this.state !== "paused") return;
      this.speakChunk();
    },

    toggle() { this.state === "playing" ? this.pause() : this.resume(); },
    next() { if (this.queue.length) this.startItem(Math.min(this.idx + 1, this.queue.length)); },
    prev() { if (this.queue.length) this.startItem(Math.max(this.idx - 1, 0)); },

    stop() {
      this.gen++;
      if (synth) synth.cancel();
      this.state = "idle";
      this.queue = [];
      this.idx = -1;
      this.emit();
    },
  };

  if (synth) {
    TTS.loadVoices();
    synth.addEventListener?.("voiceschanged", () => TTS.loadVoices());
    if (!("addEventListener" in synth)) synth.onvoiceschanged = () => TTS.loadVoices();
  }
  window.TTS = TTS;
})();
