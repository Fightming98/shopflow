import { describe, expect, it } from 'vitest'
import {
  buildPaginationParams,
  DEFAULT_PAGE,
  DEFAULT_PAGE_SIZE,
  getTotalPages,
  MAX_PAGE_SIZE,
  normalizePage,
  normalizePageSize,
} from '@/utils/pagination'

describe('分页参数处理', () => {
  it('默认页码与每页条数与后端约定一致', () => {
    expect(DEFAULT_PAGE).toBe(1)
    expect(DEFAULT_PAGE_SIZE).toBe(20)
    expect(MAX_PAGE_SIZE).toBe(100)
  })

  it('normalizePage 仅接受 >=1 的整数', () => {
    expect(normalizePage(1)).toBe(1)
    expect(normalizePage('3')).toBe(3)
    expect(normalizePage(0)).toBe(1)
    expect(normalizePage(-5)).toBe(1)
    expect(normalizePage(2.5)).toBe(1)
    expect(normalizePage('abc')).toBe(1)
    expect(normalizePage(undefined, 2)).toBe(2)
  })

  it('normalizePageSize 限制在 1–100 区间内', () => {
    expect(normalizePageSize(20)).toBe(20)
    expect(normalizePageSize('50')).toBe(50)
    expect(normalizePageSize(1)).toBe(1)
    expect(normalizePageSize(100)).toBe(100)
    expect(normalizePageSize(101)).toBe(100)
    expect(normalizePageSize(9999)).toBe(100)
    expect(normalizePageSize(0)).toBe(20)
    expect(normalizePageSize(-1)).toBe(20)
    expect(normalizePageSize('abc')).toBe(20)
  })

  it('buildPaginationParams 输出规范化后的分页查询参数', () => {
    expect(buildPaginationParams('2', '150')).toEqual({ page: 2, page_size: 100 })
    expect(buildPaginationParams(undefined, undefined)).toEqual({ page: 1, page_size: 20 })
    expect(buildPaginationParams(-1, 0)).toEqual({ page: 1, page_size: 20 })
  })

  it('getTotalPages 计算总页数', () => {
    expect(getTotalPages(0, 20)).toBe(0)
    expect(getTotalPages(-3, 20)).toBe(0)
    expect(getTotalPages(1, 20)).toBe(1)
    expect(getTotalPages(20, 20)).toBe(1)
    expect(getTotalPages(21, 20)).toBe(2)
    expect(getTotalPages(100, 20)).toBe(5)
    expect(getTotalPages(10, 0)).toBe(0)
  })
})
