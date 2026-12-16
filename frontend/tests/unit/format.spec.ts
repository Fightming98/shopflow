import { describe, expect, it } from 'vitest'
import { centsToYuanInput, formatDateTime, formatMoney, yuanToCents } from '@/utils/format'

describe('formatMoney 金额格式化', () => {
  it('将整数分转换为带两位小数的人民币文案', () => {
    expect(formatMoney(19900)).toBe('¥199.00')
    expect(formatMoney(199)).toBe('¥1.99')
    expect(formatMoney(0)).toBe('¥0.00')
    expect(formatMoney(1)).toBe('¥0.01')
    expect(formatMoney(100000)).toBe('¥1000.00')
    expect(formatMoney(12345)).toBe('¥123.45')
  })

  it('对负数与非法输入做安全退化', () => {
    expect(formatMoney(-199)).toBe('-¥1.99')
    expect(formatMoney(Number.NaN)).toBe('¥0.00')
    expect(formatMoney(Number.POSITIVE_INFINITY)).toBe('¥0.00')
  })
})

describe('centsToYuanInput 分转表单输入', () => {
  it('输出两位小数字符串', () => {
    expect(centsToYuanInput(19900)).toBe('199.00')
    expect(centsToYuanInput(199)).toBe('1.99')
    expect(centsToYuanInput(0)).toBe('0.00')
  })
})

describe('yuanToCents 元转分', () => {
  it('精确转换为整数分，避免浮点误差', () => {
    expect(yuanToCents('19.99')).toBe(1999)
    expect(yuanToCents('199')).toBe(19900)
    expect(yuanToCents('0.10')).toBe(10)
    expect(yuanToCents('0.01')).toBe(1)
    expect(yuanToCents(19.99)).toBe(1999)
    expect(yuanToCents(0)).toBe(0)
    expect(yuanToCents('  88.5  ')).toBe(8850)
  })

  it('拒绝非法金额输入', () => {
    expect(yuanToCents('')).toBeNull()
    expect(yuanToCents('   ')).toBeNull()
    expect(yuanToCents('-1')).toBeNull()
    expect(yuanToCents('1.234')).toBeNull()
    expect(yuanToCents('1,000')).toBeNull()
    expect(yuanToCents('abc')).toBeNull()
    expect(yuanToCents(null)).toBeNull()
    expect(yuanToCents(undefined)).toBeNull()
    expect(yuanToCents(-5)).toBeNull()
    expect(yuanToCents(Number.NaN)).toBeNull()
  })
})

describe('formatDateTime 时间格式化', () => {
  it('空值与非法值返回占位符', () => {
    expect(formatDateTime(null)).toBe('—')
    expect(formatDateTime(undefined)).toBe('—')
    expect(formatDateTime('')).toBe('—')
    expect(formatDateTime('not-a-date')).toBe('—')
  })

  it('将后端 UTC 时间格式化为本地 YYYY-MM-DD HH:mm:ss', () => {
    const formatted = formatDateTime('2026-01-15T08:30:00Z')
    expect(formatted).toMatch(/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$/)
  })
})
