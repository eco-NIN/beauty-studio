# V3 素材登记

ZIP 内的序号从 1 开始，对应归档中的 PNG 编号。运行包只用独立或裁至摄影区域的图层。整屏图、固化文字、胶囊、状态栏与按钮不入包。

| 用途 | 来源 | 项目文件 | 转码前尺寸 |
| --- | --- | --- | --- |
| 首页与登录页品牌花枝 | V3 首页，第 4 层，提取金色线条并使用透明底 | `brand-sprig.png` | 88 × 90 |
| 秋冬活动图 | V3 首页，第 8 层 | `season-banner.jpg` | 1040 × 329 |
| 项目摄影 | V3 首页，第 14、18、22 层的摄影区 | `cleansing.jpg`、`hydration.jpg`、`shoulder.jpg` | 340 × 365、338 × 373、340 × 366 |
| 顾问肖像 | V2 美容顾问，第 16、24 层 | `advisor-lily.jpg`、`advisor-amy.jpg` | 288 × 300、290 × 300 |
| 首页丝绸和花瓣 | V3 首页，第 1 层的装饰区域 | `home-silk.jpg` | 720 × 1212 |
| 预约丝绸和花卉 | V3 预约到店，第 1 层的装饰区域 | `booking-silk.jpg` | 720 × 1212 |
| 个人页花卉背景 | V2 我的，第 1 层去掉固定界面的区域 | `profile-floral.jpg` | 720 × 776 |
| 深层补水头图 | V3 项目详情，第 1 层避开平台控件的摄影区 | `hydration-hero.jpg` | 864 × 400 |
| 四步服务图标 | V3 项目详情，第 13–16 层的图标区域 | `step-1.jpg` 至 `step-4.jpg` | 80 × 80 |
| 黑金卡底片、皇冠与丝带 | V2 我的，第 4 层 | `member-ribbon.png` | 720 × 316 |
| 顾问和人工客服头像 | V2 我的，第 23、28 层 | `consultant.png`、`support.png` | 各 96 × 96 |
| 订单状态图标 | V2 我的，第 18–20 层的图标区；待服务时钟用 CSS 绘制，便于动态角标 | `status-review.png`、`status-completed.png`、`status-refund.png` | 54 × 54、56 × 55、58 × 54 |
| 底栏图标 | 参考附件重新绘制 | `tabs/*.png` | 72 × 72 |

资源位于 `frontend/src/static/v3/`。摄影图已压至适合页面的尺寸，小程序打包版使用压缩后的 JPEG 和 PNG，黑金卡保留透明底，使用本地 PNG 以兼容微信真机。业务图片引用集中在 `frontend/src/services/catalog.ts`，底栏图标由 `pages.json` 原生配置引用。

待补：小气泡和肩颈项目的通栏摄影原图，当前使用各自的项目封面。补水头图取自设计原图中的干净区域，保留原比例的通栏裁切。背景裁切避开了源图中的固定界面，首屏关键图在本地小程序包中随页面加载。首页与登录页品牌区使用透明花枝。

## 标题字体

品牌名、标题和黑金卡沿用宋体风格。小程序包内嵌思源宋体简体中文（Noto Serif SC）的 700 字重 WOFF 子集，覆盖源代码中的简体中文和常用数字、标点。店主输入的其他生僻字使用系统字体回退。正文、表单和按钮沿用系统黑体。

[字体上游](https://github.com/google/fonts/tree/main/ofl/notoserifsc) · [SIL OFL 1.1](../frontend/src/static/licenses/suyantang-serif-OFL.txt)

新增固定中文标题后，用上游 `NotoSerifSC[wght].ttf` 和 Python 的 `fonttools` 运行 `frontend/scripts/build-brand-serif.py` 重新生成子集。字体样式随小程序包加载，无需配置额外域名。
