<script setup>
import { computed, onBeforeUnmount, ref } from 'vue'
import {
  DEFAULT_MAX_FILE_SIZE_MB,
  hasSubmissionInput,
  validateImageFile,
  validateRecordedAudio,
} from './validation.js'

const configuredMaxFileSize = import.meta.env.VITE_MAX_FILE_SIZE_MB
const maxFileSizeMb =
  configuredMaxFileSize === undefined ? DEFAULT_MAX_FILE_SIZE_MB : Number(configuredMaxFileSize)
if (!Number.isSafeInteger(maxFileSizeMb) || maxFileSizeMb < 1) {
  throw new Error('VITE_MAX_FILE_SIZE_MB doit être un entier positif.')
}
const maxFileSizeBytes = maxFileSizeMb * 1024 * 1024

const description = ref('')
const selectedImage = ref(null)
const imagePreview = ref('')
const audioFile = ref(null)
const isRecording = ref(false)
const isPreparingAudio = ref(false)
const recordingSeconds = ref(0)
const isSending = ref(false)
const errorMessage = ref('')
const result = ref(null)
const lastSubmission = ref(null)

let mediaRecorder = null
let mediaStream = null
let recordingTimer = null
let recordedChunks = []

// Le serveur accepte 4,5 Mo par envoi : on allège les fichiers avant de les transmettre
const AUDIO_SAMPLE_RATE = 16000
const MAX_RECORDING_SECONDS = 90
const MAX_IMAGE_SIDE = 1280

const canSubmit = computed(
  () =>
    Boolean(
      !isSending.value &&
        !isRecording.value &&
        !isPreparingAudio.value &&
        hasSubmissionInput(description.value, selectedImage.value, audioFile.value),
    ),
)

const confidenceLabel = computed(() => {
  const confidence = Number(result.value?.confidence)
  return Number.isFinite(confidence)
    ? `${Math.round(Math.min(1, Math.max(0, confidence)) * 100)} %`
    : null
})

const statusClass = computed(() => {
  const status = (result.value?.ticket_status ?? '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()

  if (status.startsWith('non ') || status.includes('refus')) return 'status-rejected'
  if (/rembours|echange|expedition|dedommagement/.test(status)) return 'status-approved'
  return 'status-review'
})

function setImagePreview(file) {
  if (imagePreview.value) URL.revokeObjectURL(imagePreview.value)
  selectedImage.value = file
  imagePreview.value = file ? URL.createObjectURL(file) : ''
}

function onImageSelected(event) {
  errorMessage.value = ''
  const file = event.target.files?.[0]
  event.target.value = ''
  if (!file) return

  const validationError = validateImageFile(file, maxFileSizeBytes)
  if (validationError) {
    errorMessage.value = validationError
    return
  }

  setImagePreview(file)
}

function clearImage() {
  setImagePreview(null)
}

function stopRecordingTimer() {
  if (recordingTimer) {
    window.clearInterval(recordingTimer)
    recordingTimer = null
  }
}

function releaseMediaStream() {
  mediaStream?.getTracks().forEach((track) => track.stop())
  mediaStream = null
}

function formatDuration(seconds) {
  const minutes = Math.floor(seconds / 60)
  const remainingSeconds = seconds % 60
  return `${String(minutes).padStart(2, '0')}:${String(remainingSeconds).padStart(2, '0')}`
}

function writeString(view, offset, value) {
  for (let index = 0; index < value.length; index += 1) {
    view.setUint8(offset + index, value.charCodeAt(index))
  }
}

// Convertit en mono 16 kHz, le format attendu par Whisper
async function resampleAudio(audioBuffer) {
  const frameCount = Math.max(1, Math.ceil(audioBuffer.duration * AUDIO_SAMPLE_RATE))
  const offlineContext = new OfflineAudioContext(1, frameCount, AUDIO_SAMPLE_RATE)
  const source = offlineContext.createBufferSource()
  source.buffer = audioBuffer
  source.connect(offlineContext.destination)
  source.start()
  return offlineContext.startRendering()
}

async function compressImage(file) {
  const bitmap = await createImageBitmap(file)
  const scale = Math.min(1, MAX_IMAGE_SIDE / Math.max(bitmap.width, bitmap.height))
  const canvas = document.createElement('canvas')
  canvas.width = Math.max(1, Math.round(bitmap.width * scale))
  canvas.height = Math.max(1, Math.round(bitmap.height * scale))
  const context = canvas.getContext('2d')
  context.fillStyle = '#fff'
  context.fillRect(0, 0, canvas.width, canvas.height)
  context.drawImage(bitmap, 0, 0, canvas.width, canvas.height)
  bitmap.close()
  const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.85))
  if (!blob) throw new Error('Image illisible')
  return new File([blob], 'photo.jpg', { type: 'image/jpeg' })
}

async function convertToWav(blob) {
  const audioContext = new AudioContext()
  try {
    const audioBuffer = await resampleAudio(
      await audioContext.decodeAudioData(await blob.arrayBuffer()),
    )
    const channelCount = audioBuffer.numberOfChannels
    const bytesPerSample = 2
    const dataLength = audioBuffer.length * channelCount * bytesPerSample
    const wavBuffer = new ArrayBuffer(44 + dataLength)
    const view = new DataView(wavBuffer)

    writeString(view, 0, 'RIFF')
    view.setUint32(4, 36 + dataLength, true)
    writeString(view, 8, 'WAVE')
    writeString(view, 12, 'fmt ')
    view.setUint32(16, 16, true)
    view.setUint16(20, 1, true)
    view.setUint16(22, channelCount, true)
    view.setUint32(24, audioBuffer.sampleRate, true)
    view.setUint32(28, audioBuffer.sampleRate * channelCount * bytesPerSample, true)
    view.setUint16(32, channelCount * bytesPerSample, true)
    view.setUint16(34, bytesPerSample * 8, true)
    writeString(view, 36, 'data')
    view.setUint32(40, dataLength, true)

    let offset = 44
    for (let frame = 0; frame < audioBuffer.length; frame += 1) {
      for (let channel = 0; channel < channelCount; channel += 1) {
        const sample = Math.max(-1, Math.min(1, audioBuffer.getChannelData(channel)[frame]))
        view.setInt16(offset, sample < 0 ? sample * 0x8000 : sample * 0x7fff, true)
        offset += bytesPerSample
      }
    }

    return new Blob([wavBuffer], { type: 'audio/wav' })
  } finally {
    await audioContext.close()
  }
}

async function startRecording() {
  errorMessage.value = ''
  if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder || !window.AudioContext) {
    errorMessage.value = 'L’enregistrement audio n’est pas pris en charge par ce navigateur.'
    return
  }

  try {
    mediaStream = await navigator.mediaDevices.getUserMedia({ audio: true })
    recordedChunks = []
    mediaRecorder = new MediaRecorder(mediaStream)
    mediaRecorder.addEventListener('dataavailable', (event) => {
      if (event.data.size) recordedChunks.push(event.data)
    })
    mediaRecorder.addEventListener('stop', async () => {
      stopRecordingTimer()
      releaseMediaStream()
      isRecording.value = false
      isPreparingAudio.value = true

      try {
        const recording = new Blob(recordedChunks, {
          type: mediaRecorder?.mimeType || recordedChunks[0]?.type || 'audio/webm',
        })
        if (!recording.size) throw new Error('Aucun son n’a été enregistré.')
        const wav = await convertToWav(recording)
        const wavFile = new File([wav], 'enregistrement.wav', { type: 'audio/wav' })
        const validationError = validateRecordedAudio(wavFile, maxFileSizeBytes)
        if (validationError) throw new Error(validationError)
        audioFile.value = wavFile
      } catch (error) {
        errorMessage.value =
          error instanceof Error
            ? error.message
            : 'Impossible de convertir cet enregistrement. Essayez un autre navigateur ou réessayez.'
        audioFile.value = null
      } finally {
        isPreparingAudio.value = false
        mediaRecorder = null
      }
    })
    mediaRecorder.start()
    isRecording.value = true
    recordingSeconds.value = 0
    recordingTimer = window.setInterval(() => {
      recordingSeconds.value += 1
      if (recordingSeconds.value >= MAX_RECORDING_SECONDS) stopRecording()
    }, 1000)
  } catch {
    releaseMediaStream()
    errorMessage.value =
      'Accès au microphone refusé ou indisponible. Autorisez son utilisation puis réessayez.'
  }
}

function stopRecording() {
  if (mediaRecorder?.state === 'recording') mediaRecorder.stop()
}

function clearComposer() {
  description.value = ''
  clearImage()
  audioFile.value = null
}

async function submitRequest() {
  if (!canSubmit.value) return

  const text = description.value.trim()
  const image = selectedImage.value
  const audio = audioFile.value
  const validationError =
    (image && validateImageFile(image, maxFileSizeBytes)) ||
    (audio && validateRecordedAudio(audio, maxFileSizeBytes))
  if (validationError) {
    errorMessage.value = validationError
    return
  }

  lastSubmission.value = {
    text,
    imageName: image?.name ?? '',
    audioName: audio?.name ?? '',
  }
  result.value = null
  isSending.value = true
  errorMessage.value = ''

  try {
    const formData = new FormData()
    if (text) formData.append('description', text)
    if (image) {
      const photo = await compressImage(image).catch(() => {
        throw new Error('Cette image est illisible. Essayez avec une autre photo.')
      })
      formData.append('image', photo)
    }
    if (audio) formData.append('audio', audio, audio.name)

    const response = await fetch('/support-ticket', {
      method: 'POST',
      body: formData,
    })
    const contentType = response.headers.get('content-type') ?? ''
    const payload = contentType.includes('application/json')
      ? await response.json()
      : { detail: response.status === 413 ? 'Fichiers trop lourds. Envoyez un vocal plus court.' : '' }

    if (!response.ok) {
      const detail = payload.detail
      const message = Array.isArray(detail)
        ? detail.map((item) => item.msg).join(', ')
        : detail
      throw new Error(message || `Erreur du serveur (${response.status}).`)
    }

    result.value = payload
    clearComposer()
  } catch (error) {
    errorMessage.value =
      error instanceof TypeError
        ? 'Impossible de joindre SmartHelp. Vérifiez votre connexion puis réessayez.'
        : error.message || 'Une erreur est survenue pendant le traitement.'
  } finally {
    isSending.value = false
  }
}

onBeforeUnmount(() => {
  stopRecordingTimer()
  if (mediaRecorder?.state === 'recording') mediaRecorder.stop()
  releaseMediaStream()
  if (imagePreview.value) URL.revokeObjectURL(imagePreview.value)
})
</script>

<template>
  <div class="page-shell">
    <header class="container-lg topbar d-flex align-items-center justify-content-between border-bottom">
      <a class="brand d-inline-flex align-items-center gap-2 text-decoration-none" href="#" aria-label="SmartHelp, accueil">
        <span class="brand-mark" aria-hidden="true">
          <svg viewBox="0 0 32 32" fill="none">
            <path d="M16 3.5 27 9.8v12.4L16 28.5 5 22.2V9.8L16 3.5Z" />
            <path d="M11 16.2h10M16 11.2v10" />
          </svg>
        </span>
        <span class="brand-name">smart<span>help</span></span>
      </a>
      <div class="topbar-note d-flex align-items-center gap-2 small text-secondary">
        <span class="online-dot"></span>
        Assistant de réclamations
      </div>
    </header>

    <main class="container workspace">
      <section aria-labelledby="page-title">
        <div class="intro text-center mx-auto">
          <div class="eyebrow"><span class="sparkle">✳</span> VOTRE ASSISTANT CLIENT</div>
          <h1 id="page-title" class="display-5 fw-bold">Comment pouvons-nous <span>vous aider&nbsp;?</span></h1>
          <p class="text-secondary">
            Décrivez votre réclamation, ajoutez une photo ou enregistrez un message vocal.
            SmartHelp analyse votre demande.
          </p>
        </div>

        <div class="conversation" aria-live="polite">
          <div v-if="!lastSubmission && !isSending && !result" class="card welcome-card shadow-sm">
            <div class="card-body d-flex align-items-start gap-3 p-3">
            <div class="assistant-avatar flex-shrink-0">
              <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <path d="M12 3.5 19 7.5v9L12 20.5l-7-4v-9l7-4Z" />
                <path d="M8.5 12h7M12 8.5v7" />
              </svg>
            </div>
            <div>
              <strong>Bonjour, je suis SmartHelp</strong>
              <p class="mb-0">Envoyez votre demande avec les éléments dont vous disposez.</p>
            </div>
            </div>
          </div>

          <template v-if="lastSubmission">
            <article class="user-message rounded-4">
              <p v-if="lastSubmission.text">{{ lastSubmission.text }}</p>
              <p v-else class="attachment-intro">Voici les éléments de ma réclamation :</p>
              <div v-if="lastSubmission.imageName || lastSubmission.audioName" class="message-files d-flex flex-wrap gap-2">
                <span v-if="lastSubmission.imageName" class="badge file-chip">
                  <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
                    <rect x="3" y="3" width="14" height="14" rx="3" />
                    <circle cx="7.5" cy="7.5" r="1.5" />
                    <path d="m4 15 4-4 2.5 2 2.5-3 3 4" />
                  </svg>
                  {{ lastSubmission.imageName }}
                </span>
                <span v-if="lastSubmission.audioName" class="badge file-chip">
                  <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
                    <path d="M8 14V5l8-2v9" />
                    <circle cx="5.5" cy="14.5" r="2.5" />
                    <circle cx="13.5" cy="12.5" r="2.5" />
                  </svg>
                  Message vocal
                </span>
              </div>
            </article>
          </template>

          <div v-if="isSending" class="card thinking-card shadow-sm" role="status">
            <div class="card-body d-flex align-items-center gap-2 p-2 px-3">
            <span class="assistant-avatar small flex-shrink-0">
              <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <path d="M12 3.5 19 7.5v9L12 20.5l-7-4v-9l7-4Z" />
                <path d="M8.5 12h7M12 8.5v7" />
              </svg>
            </span>
            <span>SmartHelp analyse votre demande</span>
            <span class="typing-dots" aria-hidden="true"><i></i><i></i><i></i></span>
            </div>
          </div>

          <article v-if="result" class="card result-card shadow-sm">
            <div class="card-body p-3 p-md-4">
            <div class="result-heading d-flex align-items-center gap-2">
              <span class="assistant-avatar small flex-shrink-0">
                <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
                  <path d="M12 3.5 19 7.5v9L12 20.5l-7-4v-9l7-4Z" />
                  <path d="M8.5 12h7M12 8.5v7" />
                </svg>
              </span>
              <div>
                <strong>Analyse terminée</strong>
                <span class="result-subtitle">{{ result.ticket_id ? `Réclamation n° ${result.ticket_id}` : 'Voici le résultat de votre demande' }}</span>
              </div>
            </div>

            <div class="status-row d-flex align-items-center justify-content-between gap-3">
              <div>
                <span class="field-label">STATUT DE LA RÉCLAMATION</span>
                <span class="badge status-pill" :class="statusClass">{{ result.ticket_status }}</span>
              </div>
              <div v-if="confidenceLabel" class="confidence">
                <span class="field-label">CONFIANCE</span>
                <strong>{{ confidenceLabel }}</strong>
              </div>
            </div>

            <div v-if="result.reasoning" class="result-section border-top">
              <span class="field-label">EXPLICATION</span>
              <p>{{ result.reasoning }}</p>
            </div>
            <div v-if="result.transcription" class="result-section border-top">
              <span class="field-label">TRANSCRIPTION AUDIO</span>
              <p>{{ result.transcription }}</p>
            </div>
            <div v-if="result.description_image" class="result-section border-top">
              <span class="field-label">ANALYSE DE L’IMAGE</span>
              <p>{{ result.description_image }}</p>
            </div>
            <div v-if="result.rag_rule" class="result-section border-top">
              <span class="field-label">RÈGLE IDENTIFIÉE</span>
              <p class="rule-text">{{ result.rag_rule }}</p>
            </div>
            </div>
          </article>
        </div>

        <div class="card composer-wrap">
          <div v-if="errorMessage" class="alert alert-danger d-flex align-items-start gap-2 mx-3 mt-3 mb-0 py-2 px-3" role="alert">
            <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
              <circle cx="10" cy="10" r="7.5" />
              <path d="M10 6v4.5M10 13.5v.1" />
            </svg>
            {{ errorMessage }}
          </div>

          <div v-if="imagePreview || audioFile || isRecording || isPreparingAudio" class="attachments d-flex flex-wrap align-items-center gap-2 px-3 pt-3">
            <div v-if="imagePreview" class="attachment-preview d-inline-flex align-items-center gap-2 border rounded-3 bg-light p-1">
              <img :src="imagePreview" :alt="`Aperçu de ${selectedImage.name}`" />
              <span class="attachment-name">{{ selectedImage.name }}</span>
              <button type="button" class="btn-close remove-attachment" aria-label="Retirer l’image" @click="clearImage">
                &times;
              </button>
            </div>
            <div v-if="audioFile" class="audio-ready d-inline-flex align-items-center gap-2 border rounded-3 bg-light px-2 py-1">
              <span class="audio-icon">
                <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
                  <path d="M8 14V5l8-2v9" />
                  <circle cx="5.5" cy="14.5" r="2.5" />
                  <circle cx="13.5" cy="12.5" r="2.5" />
                </svg>
              </span>
              <span>Message vocal prêt</span>
              <button type="button" class="btn-close remove-audio" aria-label="Supprimer l’enregistrement" @click="audioFile = null">
                &times;
              </button>
            </div>
            <div v-if="isPreparingAudio" class="audio-ready d-inline-flex align-items-center border rounded-3 bg-light px-2 py-2" role="status">
              Préparation de l’enregistrement…
            </div>
            <div v-if="isRecording" class="recording-indicator d-inline-flex align-items-center gap-2 border rounded-3 px-2 py-2" role="status">
              <span class="recording-dot"></span>
              Enregistrement en cours · {{ formatDuration(recordingSeconds) }} / {{ formatDuration(MAX_RECORDING_SECONDS) }}
            </div>
          </div>

          <form class="card-body composer p-3" @submit.prevent="submitRequest">
            <label class="sr-only" for="message">Votre message</label>
            <textarea
              id="message"
              v-model="description"
              class="form-control composer-textarea"
              rows="2"
              placeholder="Écrivez votre message ici…"
              :disabled="isSending || isRecording || isPreparingAudio"
              @keydown.enter.exact.prevent="submitRequest"
            ></textarea>

            <div class="composer-actions d-flex align-items-center justify-content-between border-top pt-3 mt-2">
              <div class="input-tools d-flex align-items-center gap-2">
                <label class="btn btn-sm btn-outline-secondary tool-button" title="Ajouter une image">
                  <input
                    class="sr-only"
                    type="file"
                    accept="image/png,image/jpeg,image/jpg,image/bmp,image/webp"
                    :disabled="isSending || isRecording || isPreparingAudio"
                    @change="onImageSelected"
                  />
                  <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
                    <rect x="2.5" y="2.5" width="15" height="15" rx="3" />
                    <circle cx="7" cy="7" r="1.5" />
                    <path d="m3.5 15 4-4 2.5 2 2.5-3 4 4" />
                  </svg>
                  <span>Image</span>
                </label>

                <button
                  type="button"
                  class="btn btn-sm btn-outline-secondary tool-button"
                  :class="{ 'recording-button btn-outline-danger': isRecording }"
                  :disabled="isSending || isPreparingAudio"
                  :title="isRecording ? 'Arrêter l’enregistrement' : 'Enregistrer un message vocal'"
                  @click="isRecording ? stopRecording() : startRecording()"
                >
                  <svg v-if="!isRecording" viewBox="0 0 20 20" fill="none" aria-hidden="true">
                    <rect x="7" y="2.5" width="6" height="10" rx="3" />
                    <path d="M4.5 9.5a5.5 5.5 0 0 0 11 0M10 15v2.5M7.5 17.5h5" />
                  </svg>
                  <svg v-else viewBox="0 0 20 20" fill="none" aria-hidden="true">
                    <rect x="5" y="5" width="10" height="10" rx="2" />
                  </svg>
                  <span>{{ isRecording ? 'Arrêter' : 'Audio' }}</span>
                </button>
              </div>

              <button class="btn btn-primary send-button" type="submit" :disabled="!canSubmit">
                <span>{{ isSending ? 'Analyse…' : 'Envoyer' }}</span>
                <svg v-if="!isSending" viewBox="0 0 20 20" fill="none" aria-hidden="true">
                  <path d="M3 10h13M10 4l6 6-6 6" />
                </svg>
                <span v-else class="button-spinner" aria-hidden="true"></span>
              </button>
            </div>
          </form>

          <p class="composer-hint text-center text-secondary small mb-0 pb-3 px-2">
            Ajoutez un message, une image ou un vocal pour démarrer l’analyse.
          </p>
        </div>
      </section>

      <footer class="page-footer d-flex justify-content-between gap-3">
        <span>SmartHelp</span>
        <span>Votre demande est analysée par une IA et son texte est enregistré. Évitez les données sensibles.</span>
      </footer>
    </main>
  </div>
</template>
