import { mediaUrl, trialMediaOrigin } from './api'

declare const wx: { env: { USER_DATA_PATH: string } }

const formats: Record<string, string> = { 'image/jpeg': 'jpg', 'image/png': 'png', 'image/webp': 'webp' }
const pending = new Map<string, Promise<string>>()

export async function resolveMedia(path: string): Promise<string> {
  const media = /^\/api\/media\/([0-9a-f-]{36})$/i.exec(path)
  if (!trialMediaOrigin || !media || typeof wx === 'undefined') return mediaUrl(path)

  const id = media[1]
  const fileSystem = uni.getFileSystemManager()
  const prefix = wx.env.USER_DATA_PATH + '/suyantang-trial-' + id
  for (const extension of Object.values(formats)) {
    const file = prefix + '.' + extension
    try {
      fileSystem.accessSync(file)
      return file
    } catch {
      // Try the next supported image type before requesting the image.
    }
  }

  const inProgress = pending.get(id)
  if (inProgress) return inProgress
  const request = new Promise<string>(resolve => {
    uni.request({
      url: trialMediaOrigin + path,
      timeout: 5000,
      responseType: 'arraybuffer',
      header: { Accept: 'image/*', 'ngrok-skip-browser-warning': 'true' },
      success(response) {
        const headers = response.header as Record<string, string>
        const typeKey = Object.keys(headers || {}).find(key => key.toLowerCase() === 'content-type')
        const extension = typeKey && formats[headers[typeKey].split(';')[0].trim().toLowerCase()]
        if (response.statusCode !== 200 || !extension || !(response.data instanceof ArrayBuffer) || !response.data.byteLength) {
          resolve('')
          return
        }
        const filePath = prefix + '.' + extension
        fileSystem.writeFile({ filePath, data: response.data, success: () => resolve(filePath), fail: () => resolve('') })
      },
      fail: () => resolve(''),
    })
  }).finally(() => pending.delete(id))
  pending.set(id, request)
  return request
}
