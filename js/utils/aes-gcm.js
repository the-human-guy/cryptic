// based on: https://github.com/bradyjoslin/webcrypto-example/blob/master/script.js
import {
  SALT_BYTE_SIZE,
  PBKDF2_ITERATIONS,
  ALGORITHMS,
} from './aes-file-format.js'

export { SALT_BYTE_SIZE }
export const IV_BYTE_SIZE = ALGORITHMS.gcm.ivByteSize // 96-bit nonce, as recommended for GCM
export const TAG_BYTE_SIZE = 16

const buff_to_base64 = (buff) =>
  btoa(
    new Uint8Array(buff).reduce(
      (data, byte) => data + String.fromCharCode(byte),
      '',
    ),
  )

const getPasswordKey = (password) =>
  window.crypto.subtle.importKey(
    'raw',
    new TextEncoder().encode(password),
    'PBKDF2',
    false,
    ['deriveKey'],
  )

const deriveKey = (passwordKey, salt, iterations, keyUsage, extractableKey) =>
  window.crypto.subtle.deriveKey(
    {
      name: 'PBKDF2',
      salt,
      iterations,
      hash: 'SHA-256',
    },
    passwordKey,
    { name: 'AES-GCM', length: 256 },
    extractableKey === true,
    keyUsage,
  )

/*
  secretData: ArrayBuffer,
  password: plaintext,
  additionalData: authenticated but not encrypted data (e.g. the file header), optional
*/
export async function encrypt({
  input: secretData,
  password,
  extractableKey = false,
  iterations = PBKDF2_ITERATIONS,
  additionalData,
}) {
  const salt = window.crypto.getRandomValues(new Uint8Array(SALT_BYTE_SIZE)) // 128-bit salt
  const iv = window.crypto.getRandomValues(new Uint8Array(IV_BYTE_SIZE))
  const passwordKey = await getPasswordKey(password)
  const aesKey = await deriveKey(
    passwordKey,
    salt,
    iterations,
    extractableKey === true ? ['encrypt', 'decrypt'] : ['encrypt'],
    extractableKey === true,
  )

  // cipherText is ArrayBuffer: encrypted data followed by the authentication tag
  const cipherText = await window.crypto.subtle.encrypt(
    {
      name: 'AES-GCM',
      iv,
      tagLength: TAG_BYTE_SIZE * 8,
      ...(additionalData ? { additionalData } : {}),
    },
    aesKey,
    secretData,
  )

  const cipherTextWithoutAuthTag = cipherText.slice(
    0,
    cipherText.byteLength - TAG_BYTE_SIZE,
  )
  const authTag = cipherText.slice(cipherText.byteLength - TAG_BYTE_SIZE)
  let aesKeyExtracted = 'non-extractable key'
  if (extractableKey === true) {
    aesKeyExtracted = await window.crypto.subtle.exportKey('raw', aesKey)
    aesKeyExtracted = buff_to_base64(aesKeyExtracted)
  }

  return {
    info: {
      aesKeyExtracted_base64: aesKeyExtracted,
      cipherText_base64: buff_to_base64(cipherText),
      cipherTextWithoutAuthTag_base64: buff_to_base64(
        cipherTextWithoutAuthTag,
      ),
      authTag_base64: buff_to_base64(authTag),
      salt_base64: buff_to_base64(salt.buffer),
      iv_base64: buff_to_base64(iv.buffer),
      pbkdf2Iterations: String(iterations),
    },
    cipherText,
    iv,
    salt,
  }
}

/*
  cipherText: encrypted data followed by the authentication tag (without salt / IV / header)
  throws if the password is wrong or anything (incl. additionalData) was tampered with
*/
export async function decrypt({
  input: cipherText,
  password,
  salt,
  iv,
  iterations = PBKDF2_ITERATIONS,
  additionalData,
}) {
  const passwordKey = await getPasswordKey(password)
  const aesKey = await deriveKey(
    passwordKey,
    salt,
    iterations,
    ['decrypt'],
    false,
  )
  return window.crypto.subtle.decrypt(
    {
      name: 'AES-GCM',
      iv,
      tagLength: TAG_BYTE_SIZE * 8,
      ...(additionalData ? { additionalData } : {}),
    },
    aesKey,
    cipherText,
  )
}
