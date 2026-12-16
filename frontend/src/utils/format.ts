/**
 * 金额与日期展示工具。
 * 后端金额统一为整数「分」，仅在展示层转换为元；提交接口时仍使用整数分。
 */

/** 将整数分格式化为人民币文案，如 19900 -> ¥199.00、199 -> ¥1.99 */
export function formatMoney(cents: number): string {
  if (!Number.isFinite(cents)) return '¥0.00'
  const rounded = Math.round(cents)
  const sign = rounded < 0 ? '-' : ''
  const abs = Math.abs(rounded)
  const yuan = Math.floor(abs / 100)
  const fen = abs % 100
  return `${sign}¥${yuan}.${fen.toString().padStart(2, '0')}`
}

/** 将整数分转换为表单输入使用的两位小数字符串，如 19900 -> "199.00" */
export function centsToYuanInput(cents: number): string {
  if (!Number.isFinite(cents)) return '0.00'
  const rounded = Math.max(0, Math.round(cents))
  return `${Math.floor(rounded / 100)}.${(rounded % 100).toString().padStart(2, '0')}`
}

/**
 * 将用户输入的元金额（字符串或数字）精确转换为整数分。
 * 使用字符串拆分计算，避免 19.99 * 100 这类浮点误差；非法输入返回 null。
 * 允许最多两位小数、非负、不带千分位。
 */
export function yuanToCents(input: string | number | null | undefined): number | null {
  if (input === null || input === undefined) return null
  let text: string
  if (typeof input === 'number') {
    if (!Number.isFinite(input) || input < 0) return null
    // 表单组件按两位小数约束输入，先固定两位再走字符串解析保证精度。
    text = input.toFixed(2)
  } else {
    text = input.trim()
  }
  if (!/^\d+(\.\d{1,2})?$/.test(text)) return null
  const [yuanPart = '0', fenPart = ''] = text.split('.')
  const yuan = Number(yuanPart)
  const fen = Number((fenPart + '00').slice(0, 2))
  const cents = yuan * 100 + fen
  if (!Number.isSafeInteger(cents)) return null
  return cents
}

/** 将后端 UTC ISO 时间格式化为本地时间 YYYY-MM-DD HH:mm:ss */
export function formatDateTime(value: string | null | undefined): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  const pad = (n: number) => n.toString().padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(
    date.getHours(),
  )}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`
}
