export const DEFAULT_MAX_FILE_SIZE_MB = 50
export const DEFAULT_MAX_FILE_SIZE_BYTES = DEFAULT_MAX_FILE_SIZE_MB * 1024 * 1024

const imageExtensions = new Set(['.png', '.jpg', '.jpeg', '.bmp', '.webp'])
const imageMimeTypes = new Set([
  'image/png',
  'image/jpeg',
  'image/jpg',
  'image/bmp',
  'image/webp',
])

export function hasSubmissionInput(description, image, audio) {
  return Boolean(description.trim() || image || audio)
}

export function validateImageFile(file, maxFileSizeBytes = DEFAULT_MAX_FILE_SIZE_BYTES) {
  if (file.size > maxFileSizeBytes) {
    return `Fichier trop lourd (maximum ${Math.floor(maxFileSizeBytes / 1024 / 1024)} Mo).`
  }
  if (file.size === 0) return 'Le fichier image est vide.'

  const extension = file.name.match(/\.[^.]+$/)?.[0].toLowerCase()
  if (!extension || !imageExtensions.has(extension)) {
    return 'Extension image non supportée. Utilisez PNG, JPG, JPEG, BMP ou WebP.'
  }
  if (!imageMimeTypes.has(file.type)) {
    return 'Type MIME image non supporté.'
  }
  return null
}

export function validateRecordedAudio(file, maxFileSizeBytes = DEFAULT_MAX_FILE_SIZE_BYTES) {
  if (file.size > maxFileSizeBytes) {
    return `Fichier trop lourd (maximum ${Math.floor(maxFileSizeBytes / 1024 / 1024)} Mo).`
  }
  if (file.size === 0) return 'L’enregistrement audio est vide.'
  if (file.name.split('.').pop()?.toLowerCase() !== 'wav') {
    return 'L’enregistrement doit être au format WAV.'
  }
  if (file.type !== 'audio/wav') {
    return 'Type MIME audio non supporté. Le format WAV est requis.'
  }
  return null
}
