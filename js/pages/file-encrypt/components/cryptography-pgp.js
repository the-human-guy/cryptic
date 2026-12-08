import {
  encrypt,
  decrypt,
  generateKeys,
  parseKeys,
} from '../../../utils/pgp.js'
import { selectFileAndRead, downloadText } from '../../../utils/files.js'
import { PasswordInput } from '../../../components/password-input.js'
import { InputSmartCover } from '../../../components/input-smart-cover.js'

const { useEffect, useState } = React

export const CryptographyPGP = ({ arrayBuffer, children }) => {
  const [passphrase, setPassphrase] = useState('')
  const [privateKey, setPrivateKey] = useState('')
  const [publicKey, setPublicKey] = useState('')
  const [revocationCertificate, setRevocationCertificate] = useState('')
  const [cryptoInfo, setCryptoInfo] = useState(null)
  const onGenerateKeys = async () => {
    try {
      const { privateKey, publicKey, revocationCertificate } =
        await generateKeys({ passphrase })
      setPrivateKey(privateKey)
      setPublicKey(publicKey)
      setRevocationCertificate(revocationCertificate)
    } catch (err) {
      console.error('Key generation failed: ', err)
      alert('Key generation failed: ' + err.message)
    }
  }

  const onDownloadKeys = async () => {
    downloadText(privateKey + '\n\n' + publicKey, 'keys.txt')
  }

  const onEncrypt = async (onSuccess) => {
    if (arrayBuffer) {
      try {
        const encrypted = await encrypt({
          input: arrayBuffer,
          publicKeyArmored: publicKey,
          passphrase,
          // signingPrivateKeyArmored,
        })

        // pass the Uint8Array itself: its .buffer may be larger than the view
        onSuccess(encrypted)
      } catch (err) {
        console.error('Encryption failed: ', err)
        alert('Encryption failed: ' + err.message)
      }
    }
  }

  const onDecrypt = async (onSuccess) => {
    if (arrayBuffer) {
      try {
        // const { salt, iv } = selectedPackageMode.unpack(arrayBuffer)
        const decrypted = await decrypt({
          input: arrayBuffer,
          passphrase,
          privateKeyArmored: privateKey,
          // verificationPublicKey,
        })
        onSuccess(decrypted)
      } catch (err) {
        console.error('Decryption failed: ', err)
        alert('Decryption failed: ' + err.message)
      }
    }
  }

  return (
    <div>
      <button
        data-testid='pgp-btn-upload-keys'
        onClick={async () => {
          const text = await selectFileAndRead()
          if (text == null) return
          const { privKey, pubKey } = parseKeys(text)
          setPrivateKey(privKey || '')
          setPublicKey(pubKey || '')
        }}
      >
        Upload keys
      </button>

      <div
        className='row m-0'
        style={{
          display: 'flex',
          alignItems: 'center',
          flexDirection: 'row',
        }}
      >
        <PasswordInput
          onChange={(e) => setPassphrase(e.target.value)}
          value={passphrase}
          placeholder='Passphrase'
          id='input-pass'
          data-testid='pgp-input-passphrase'
          className='m-0'
        />
        <button data-testid='pgp-gen-keys-btn' onClick={onGenerateKeys}>
          Generate keys
        </button>
      </div>

      <div>
        <InputSmartCover
          onChange={setPrivateKey}
          value={privateKey}
          name='privateKey'
          data-testid='pgp-privkey-cover'
          actionCopy
          actionDownload
          actionUpload
          actionDelete
        >
          <textarea
            onChange={(e) => setPrivateKey(e.target.value)}
            value={privateKey}
            id='privateKey'
            name='privateKey'
            placeholder='Private Key'
            cols='30'
            rows='3'
            data-testid='pgp-input-privkey'
            style={{ width: '100%' }}
          />
        </InputSmartCover>
      </div>

      <div>
        {' '}
        <InputSmartCover
          onChange={setPublicKey}
          value={publicKey}
          name='publicKey'
          data-testid='pgp-pubkey-cover'
          actionCopy
          actionDownload
          actionUpload
          actionDelete
        >
          <textarea
            onChange={(e) => setPublicKey(e.target.value)}
            value={publicKey}
            id='publicKey'
            name='publicKey'
            placeholder='Public Key'
            cols='30'
            rows='3'
            data-testid='pgp-input-pubkey'
            style={{ width: '100%' }}
          />
        </InputSmartCover>
      </div>

      {!!privateKey && !!publicKey && (
        <button data-testid='pgp-btn-download-keys' onClick={onDownloadKeys}>
          Download keys
        </button>
      )}

      {!!revocationCertificate && (
        <InputSmartCover
          value={revocationCertificate}
          name='revocCert'
          data-testid='pgp-revoc-cert-cover'
          actionCopy
          actionDownload
        >
          {/* a textarea keeps the newlines of the armored certificate (an <input> strips them) */}
          <textarea
            data-testid='pgp-revoc-cert-input'
            name='revocCert'
            value={revocationCertificate}
            placeholder='Revocation certificate'
            rows='3'
            style={{ width: '100%' }}
            readOnly
          />
        </InputSmartCover>
      )}

      {children({ onEncrypt, onDecrypt })}
    </div>
  )
}
