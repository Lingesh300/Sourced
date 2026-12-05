const { createWorker } = require('tesseract.js')
const { langPath } = require('@tesseract.js-data/eng')

async function read() {
  const chunks = []
  for await (const chunk of process.stdin) chunks.push(chunk)
  const worker = await createWorker('eng', 1, { langPath, cacheMethod: 'none' })
  try {
    const result = await worker.recognize(Buffer.concat(chunks))
    process.stdout.write(result.data.text)
  } finally {
    await worker.terminate()
  }
}
read().catch(() => { process.exitCode = 1 })
