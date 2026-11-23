/**
 * 第 427 项：详情栏启动状态。
 * 用户首次使用默认打开（很多人靠详情栏看文档/图片）；
 * 之后严格记住最后一次选择：关过就不再自动打开，直到用户自己再开。
 */
export function previewOpenOnStart(
  read: () => string | null = () => localStorage.getItem('sb_pv'),
): boolean {
  try {
    const saved = read()
    return saved === null ? true : saved === '1'
  } catch {
    // localStorage 被禁用时仍按“首次使用”处理，不能因为读不到就让详情栏消失
    return true
  }
}
