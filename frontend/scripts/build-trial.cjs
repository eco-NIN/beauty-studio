const { spawnSync } = require('node:child_process')
const fs = require('node:fs')
const path = require('node:path')

const appId = process.env.WECHAT_APP_ID?.trim()
const rawUrl = process.env.VITE_API_BASE_URL?.trim()
if (!appId || !/^wx[a-f0-9]{16}$/i.test(appId)) throw new Error('请设置试用小程序的 WECHAT_APP_ID。')
let url
try { url = new URL(rawUrl) } catch { throw new Error('请设置 VITE_API_BASE_URL 为试用 API 的 HTTPS 地址。') }
if (url.protocol !== 'https:' || url.username || url.password || url.pathname !== '/' || url.search || url.hash) {
  throw new Error('VITE_API_BASE_URL 必须是 HTTPS 源地址，例如 https://trial.example.com。')
}

const root = path.resolve(__dirname, '..')
const output = path.join(root, 'dist', 'trial', 'mp-weixin')
const npmCli = process.env.npm_execpath
if (!npmCli) throw new Error('请使用 npm run build:trial。')
const result = spawnSync(process.execPath, [npmCli, 'run', 'build:mp-weixin'], {
  cwd: root, stdio: 'inherit',
  env: { ...process.env, UNI_OUTPUT_DIR: output, VITE_BOOKING_MODE: 'api', VITE_API_BASE_URL: url.origin },
})
if (result.error) throw result.error
if (result.status !== 0) process.exit(result.status ?? 1)
const configFile = path.join(output, 'project.config.json')
const config = JSON.parse(fs.readFileSync(configFile, 'utf8'))
config.appid = appId
config.projectname = '素颜堂'
config.setting.urlCheck = true
const packOptions = config.packOptions ??= {}
const include = packOptions.include ??= []
// Keep local artwork used through runtime paths when WeChat excludes unused files.
for (const value of ['static/v3', 'static/licenses']) {
  if (!include.some(item => item.type === 'folder' && item.value === value)) {
    include.push({ type: 'folder', value })
  }
}
fs.writeFileSync(configFile, JSON.stringify(config, null, 2) + '\n')
console.log('试用构建已生成，请在微信开发者工具中导入：' + output)
