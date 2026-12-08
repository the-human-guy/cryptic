import * as gcm from '../../../utils/aes-gcm.js'
import * as cbc from '../../../utils/aes-cbc.js'
import * as fileFormat from '../../../utils/aes-file-format.js'

import { PasswordInput } from '../../../components/password-input.js'
import { InputSmartCover } from '../../../components/input-smart-cover.js'
const { useState } = React

// mode = 'cbc' | 'gcm'
export const CryptographyAES = ({ mode = 'gcm', arrayBuffer, children }) => {
  const utils = mode === 'gcm' ? gcm : cbc
  const [passphrase, setPassphrase] = useState('')
  const [cryptoInfo, setCryptoInfo] = useState(null)
  const [isKeyExtractable, selectKeyExtractability] = useState(false)

  const encryptAes256 = async (onSuccess) => {
    if (!passphrase) {
      return alert('Please enter a passphrase')
    }
    if (arrayBuffer) {
      try {
        const iterations = fileFormat.PBKDF2_ITERATIONS
        const header = fileFormat.buildHeader(mode, iterations)
        const encrypted = await utils.encrypt({
          input: arrayBuffer,
          password: passphrase,
          extractableKey: isKeyExtractable,
          iterations,
          additionalData: header, // authenticated by GCM, ignored by CBC
        })

        setCryptoInfo(encrypted.info)
        onSuccess(fileFormat.pack({ header, ...encrypted }))
      } catch (err) {
        console.error('Encryption failed: ', err)
        alert('Encryption failed')
      }
    }
  }

  const decryptAes256 = async (onSuccess) => {
    if (!passphrase) {
      return alert('Please enter a passphrase')
    }
    if (arrayBuffer) {
      try {
        const { header, iterations, salt, iv, cipherText } =
          fileFormat.unpack(arrayBuffer, mode)
        const decrypted = await utils.decrypt({
          input: cipherText,
          password: passphrase,
          iv,
          salt,
          iterations,
          additionalData: header || undefined,
        })
        onSuccess(decrypted)
      } catch (err) {
        console.error('Decryption failed: ', err)
        alert(
          'Decryption failed: ' +
            (err.name === 'OperationError'
              ? 'wrong passphrase or corrupted file'
              : err.message),
        )
      }
    }
  }

  return (
    <>
      <div>
        <label htmlFor='input-pass'>Input passphrase (ex. 123456)</label>
        <PasswordInput
          onChange={(e) => setPassphrase(e.target.value)}
          data-testid={`aes-passphrase-input`}
          id='input-pass'
        />
      </div>

      <legend>Cryptography</legend>

      <select
        onChange={(e) => selectKeyExtractability(e.target.value === 'true')}
        value={String(isKeyExtractable)}
        data-testid={`aes-key-extractability-selector`}
      >
        <option value='false'>
          Non-extractable AES key (safe, encrypt-only)
        </option>
        <option value='true'>
          Extractable AES key (unsafe, encrypt+decrypt)
        </option>
      </select>

      {!!cryptoInfo && (
        <details className='card'>
          <summary>Details</summary>
          <div className='pt-1'>
            {Object.entries(cryptoInfo).map(([propName, propValue]) => (
              <React.Fragment key={propName}>
                <label htmlFor={'cryptoInfo_' + propName}>
                  <b>{propName}</b>
                </label>

                <InputSmartCover
                  value={propValue}
                  name={propName}
                  actionCopy
                  actionDownload
                  data-testid={'cryptoInfo_' + propName}
                >
                  <input
                    type='text'
                    id={'cryptoInfo_' + propName}
                    value={propValue}
                    disabled
                  />
                </InputSmartCover>
              </React.Fragment>
            ))}
          </div>
        </details>
      )}
      {children({ onEncrypt: encryptAes256, onDecrypt: decryptAes256 })}
    </>
  )
}
