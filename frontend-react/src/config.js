// Backend WebSocket URL. Change host/port if your FastAPI runs elsewhere.
const HOST = location.hostname || "127.0.0.1";
export const WS_URL = `ws://${HOST}:8000/ws/voice`;

// VAD (auto-stop on silence) tuning — adjust per mic if needed.
export const SPEECH_THRESH = 0.025; // RMS above this = speech
export const SILENCE_MS = 1300; // pause this long after speech => utterance over
