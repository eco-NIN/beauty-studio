export function getPageInsets() {
  const statusBar = uni.getWindowInfo?.()?.statusBarHeight ?? 20
  const capsule = uni.getMenuButtonBoundingClientRect?.()
  if (!capsule || capsule.height <= 0 || capsule.top < statusBar || capsule.bottom <= capsule.top) {
    return { capsuleBottom: statusBar + 44, backTop: statusBar }
  }
  return {
    capsuleBottom: capsule.bottom,
    backTop: Math.max(statusBar, Math.round(capsule.top + (capsule.height - 44) / 2)),
  }
}
