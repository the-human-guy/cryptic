/* Auxiliary function to open a file selection dialog */
export function selectFile() {
  return new Promise((resolve) => {
    const input = document.createElement('input')
    input.setAttribute('type', 'file')
    input.addEventListener(
      'change',
      (e) => {
        resolve(e.target.files[0] || null)
      },
      false,
    )
    // the file dialog was closed without choosing a file
    input.addEventListener('cancel', () => resolve(null), false)
    input.click()
  })
}

/* Auxiliary function to read data from a file */
export function readFile(file, readerFunc = 'readAsText') {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.addEventListener('load', (e) => {
      resolve(e.target.result)
    })
    reader.addEventListener('error', () => reject(reader.error))
    reader[readerFunc](file)
  })
}

//readAsBinaryString
//readAsArrayBuffer
//readAsDataURL
export async function selectFileAndRead(readerFunc = 'readAsText') {
  const file = await selectFile()
  if (!file) return null
  const content = await readFile(file, readerFunc)
  return content
}

export const downloadFile = (file) => {
  const tempEl = document.createElement('a')
  const url = window.URL.createObjectURL(file)
  tempEl.href = url
  tempEl.download = file.name
  document.body.appendChild(tempEl)
  tempEl.click()
  tempEl.remove()
  // revoking synchronously can cancel the download in some browsers
  setTimeout(() => window.URL.revokeObjectURL(url), 60 * 1000)
}

export const downloadText = (text, fileName = 'new-file.txt') => {
  return downloadFile(
    new File([new Blob([text])], fileName, { type: 'text/plain' }),
  )
}
