import { SPEECH_THRESH, SILENCE_MS } from "./config.js";

// Mic capture + energy-based Voice Activity Detection.
// Auto-starts recording when you speak, stops ~1.3s after you pause,
// and hands the recorded utterance (webm blob) to onUtterance.
export class MicVAD {
  constructor({ onUtterance, onSpeechStart, onLevel }) {
    this.onUtterance = onUtterance;
    this.onSpeechStart = onSpeechStart;
    this.onLevel = onLevel;
    this.active = false;
    this.recording = false;
    this.speaking = false;
    this.silenceTimer = null;
    this.chunks = [];
  }

  async start() {
    this.stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true },
    });
    this.ctx = new (window.AudioContext || window.webkitAudioContext)();
    const src = this.ctx.createMediaStreamSource(this.stream);
    this.analyser = this.ctx.createAnalyser();
    this.analyser.fftSize = 1024;
    src.connect(this.analyser);
    this.buf = new Uint8Array(this.analyser.fftSize);

    this.recorder = new MediaRecorder(this.stream);
    this.recorder.ondataavailable = (e) => {
      if (e.data.size > 0) this.chunks.push(e.data);
    };
    this.recorder.onstop = () => {
      const blob = new Blob(this.chunks, { type: "audio/webm" });
      this.chunks = [];
      if (blob.size > 1200) this.onUtterance?.(blob);
    };

    this.active = true;
    this._loop();
  }

  _loop = () => {
    if (!this.active) return;
    this.analyser.getByteTimeDomainData(this.buf);
    let sum = 0;
    for (let i = 0; i < this.buf.length; i++) {
      const v = (this.buf[i] - 128) / 128;
      sum += v * v;
    }
    const rms = Math.sqrt(sum / this.buf.length);
    this.onLevel?.(rms);

    if (rms > SPEECH_THRESH) {
      if (!this.speaking) this.onSpeechStart?.(); // barge-in trigger
      this.speaking = true;
      if (this.silenceTimer) {
        clearTimeout(this.silenceTimer);
        this.silenceTimer = null;
      }
      if (!this.recording) {
        this.chunks = [];
        this.recorder.start();
        this.recording = true;
      }
    } else if (this.recording && this.speaking && !this.silenceTimer) {
      this.silenceTimer = setTimeout(() => {
        if (this.recording) {
          try {
            this.recorder.stop();
          } catch (e) {}
          this.recording = false;
        }
        this.speaking = false;
        this.silenceTimer = null;
      }, SILENCE_MS);
    }
    requestAnimationFrame(this._loop);
  };

  stop() {
    this.active = false;
    if (this.recording) {
      try {
        this.recorder.stop();
      } catch (e) {}
      this.recording = false;
    }
    this.stream?.getTracks().forEach((t) => t.stop());
    this.ctx?.close();
  }
}
