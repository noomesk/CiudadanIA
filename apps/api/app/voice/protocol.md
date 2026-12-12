# Voz · protocolo interno

- El front tiene dos caminos:
  1. **Web Speech del navegador** (por defecto, gratis, es-CO): el navegador transcribe y envía `text`.
  2. **STT en el servidor**: el front envía `audio_chunk` (base64) por el WebSocket y cierra con `audio_end`.
- El servidor pasa los trozos a `SttProvider.transcribe_stream()` y reenvía al cliente
  `transcript_partial` mientras llegan y `transcript_final` al terminar. Con el texto final
  corre el mismo pipeline que con `text`.
- Formato recomendado: `audio/webm;codecs=opus` de `MediaRecorder`, trozos de 250 ms.
- **Privacidad:** el audio vive solo en memoria durante la sesión; no se escribe a disco ni a
  observabilidad. Límite por trozo: 512 KB en base64.
- Proveedores: `mock` (decodifica los trozos como texto UTF-8, para tests) y `example_real` (esqueleto).
