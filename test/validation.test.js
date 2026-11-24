import assert from 'node:assert/strict'
import test from 'node:test'
import {
  DEFAULT_MAX_FILE_SIZE_BYTES,
  hasSubmissionInput,
  validateImageFile,
  validateRecordedAudio,
} from '../src/validation.js'

test('requires at least one non-empty text or attachment', () => {
  assert.equal(hasSubmissionInput('', null, null), false)
  assert.equal(hasSubmissionInput('   ', null, null), false)
  assert.equal(hasSubmissionInput('Réclamation', null, null), true)
  assert.equal(hasSubmissionInput('', { name: 'photo.jpg' }, null), true)
  assert.equal(hasSubmissionInput('', null, { name: 'audio.wav' }), true)
})

test('accepts supported image extensions and MIME types within the API limit', () => {
  assert.equal(
    validateImageFile({ name: 'Produit.JPG', type: 'image/jpeg', size: DEFAULT_MAX_FILE_SIZE_BYTES }),
    null,
  )
  assert.equal(
    validateImageFile({ name: 'produit.webp', type: 'image/webp', size: DEFAULT_MAX_FILE_SIZE_BYTES + 1 }),
    `Fichier trop lourd (maximum ${Math.floor(DEFAULT_MAX_FILE_SIZE_BYTES / 1024 / 1024)} Mo).`,
  )
})

test('rejects images when extension, MIME type, or content size is invalid', () => {
  assert.match(validateImageFile({ name: 'produit.gif', type: 'image/gif', size: 12 }), /Extension/)
  assert.match(validateImageFile({ name: 'produit.png', type: 'image/gif', size: 12 }), /MIME/)
  assert.match(validateImageFile({ name: 'produit.png', type: 'image/png', size: 0 }), /vide/)
})

test('only accepts non-empty WAV recordings supported by the backend', () => {
  assert.equal(validateRecordedAudio({ name: 'enregistrement.wav', type: 'audio/wav', size: 12 }), null)
  assert.match(
    validateRecordedAudio({
      name: 'enregistrement.wav',
      type: 'audio/wav',
      size: DEFAULT_MAX_FILE_SIZE_BYTES + 1,
    }),
    /trop lourd/,
  )
  assert.match(validateRecordedAudio({ name: 'enregistrement.webm', type: 'audio/webm', size: 12 }), /WAV/)
  assert.match(validateRecordedAudio({ name: 'enregistrement.wav', type: 'audio/wav', size: 0 }), /vide/)
})
