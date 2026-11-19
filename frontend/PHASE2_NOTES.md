# GCC Voice Assistant – Phase 2

## Included
- Manual recording only: tap the microphone to start, tap again to stop; the transcript is reviewed and sent by the user.
- Live/interim speech transcription in the voice page.
- Optional spoken chatbot answers using the browser SpeechSynthesis API.
- Existing chat history, conversation session IDs, and backend/RAG flow are reused.

## Browser notes
- Speech recognition support varies by browser. Use a current Chrome or Edge browser and allow microphone permission.
- Spoken responses require browser SpeechSynthesis support.
- The frontend build was syntax-checked. A full Vite build/browser test could not be run in this environment because the project dependencies are not installed and the package registry is unavailable.
