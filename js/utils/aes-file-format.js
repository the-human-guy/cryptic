/*
  File format of AES-encrypted files (version 1):

  offset  size  field
  0       7     magic "CRYPTIC" (ASCII)
  7       1     format version (1)
  8       1     algorithm: 1 = AES-256-GCM, 2 = AES-256-CBC
  9       4     PBKDF2-HMAC-SHA256 iterations (uint32, big-endian)
  13      16    PBKDF2 salt
  29      12|16 IV (12 bytes for GCM, 16 bytes for CBC)
  ...           ciphertext (GCM: followed by its 16-byte authentication tag)

  With GCM the 13 header bytes are authenticated as "additional data", so any change
  to them is detected. CBC provides no integrity protection (as the standard prescribes).

  Legacy files (before the header was introduced) are: salt + IV + ciphertext,
  with 250000 PBKDF2 iterations.
*/

export const MAGIC = new TextEncoder().encode('CRYPTIC')
export const FORMAT_VERSION = 1
export const HEADER_BYTE_SIZE = MAGIC.byteLength + 1 + 1 + 4
export const SALT_BYTE_SIZE = 16

export const PBKDF2_ITERATIONS = 600000 // OWASP recommendation for PBKDF2-HMAC-SHA256
export const LEGACY_PBKDF2_ITERATIONS = 250000
// refuse absurd values from a (possibly crafted) header, which would freeze the browser
const MAX_PBKDF2_ITERATIONS = 10000000

export const ALGORITHMS = {
  gcm: { id: 1, label: 'AES-256-GCM', ivByteSize: 12 },
  cbc: { id: 2, label: 'AES-256-CBC', ivByteSize: 16 },
}

const algorithmById = (id) =>
  Object.entries(ALGORITHMS).find(([, algo]) => algo.id === id)

export const buildHeader = (mode, iterations = PBKDF2_ITERATIONS) => {
  const header = new Uint8Array(HEADER_BYTE_SIZE)
  header.set(MAGIC, 0)
  const view = new DataView(header.buffer)
  view.setUint8(MAGIC.byteLength, FORMAT_VERSION)
  view.setUint8(MAGIC.byteLength + 1, ALGORITHMS[mode].id)
  view.setUint32(MAGIC.byteLength + 2, iterations, false)
  return header
}

export const hasHeader = (bytes) =>
  bytes.byteLength >= HEADER_BYTE_SIZE &&
  MAGIC.every((byte, i) => bytes[i] === byte)

export const pack = ({ header, salt, iv, cipherText }) => {
  const cipherTextBytes = new Uint8Array(cipherText)
  const out = new Uint8Array(
    header.byteLength +
      salt.byteLength +
      iv.byteLength +
      cipherTextBytes.byteLength,
  )
  let offset = 0
  for (const part of [header, salt, iv, cipherTextBytes]) {
    out.set(part, offset)
    offset += part.byteLength
  }
  return out.buffer
}

/*
  Splits an encrypted file into its parts, for decryption with `mode` ('gcm' | 'cbc').
  Returns { header, iterations, salt, iv, cipherText, legacy }
  (header is null for legacy files).
*/
export const unpack = (arrayBuffer, mode) => {
  const bytes = new Uint8Array(arrayBuffer)
  let header = null
  let iterations = LEGACY_PBKDF2_ITERATIONS
  let offset = 0

  if (hasHeader(bytes)) {
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength)
    const version = view.getUint8(MAGIC.byteLength)
    if (version !== FORMAT_VERSION) {
      throw new Error(`Unsupported file format version: ${version}`)
    }
    const [fileMode, fileAlgo] =
      algorithmById(view.getUint8(MAGIC.byteLength + 1)) || []
    if (!fileAlgo) {
      throw new Error('Unknown encryption algorithm in file header')
    }
    if (fileMode !== mode) {
      throw new Error(
        `This file was encrypted with ${fileAlgo.label}, select it to decrypt`,
      )
    }
    iterations = view.getUint32(MAGIC.byteLength + 2, false)
    if (iterations < 1 || iterations > MAX_PBKDF2_ITERATIONS) {
      throw new Error(`Invalid PBKDF2 iteration count: ${iterations}`)
    }
    header = bytes.slice(0, HEADER_BYTE_SIZE)
    offset = HEADER_BYTE_SIZE
  }

  const ivByteSize = ALGORITHMS[mode].ivByteSize
  if (bytes.byteLength < offset + SALT_BYTE_SIZE + ivByteSize) {
    throw new Error('File is too short to be encrypted with AES')
  }
  const salt = bytes.slice(offset, offset + SALT_BYTE_SIZE)
  offset += SALT_BYTE_SIZE
  const iv = bytes.slice(offset, offset + ivByteSize)
  offset += ivByteSize
  const cipherText = bytes.slice(offset)

  return { header, iterations, salt, iv, cipherText, legacy: !header }
}
