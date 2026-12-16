import { describe, expect, it } from 'vitest'
import {
  buildProductListParams,
  buildProductRouteQuery,
  filtersToForm,
  formToFilters,
  MAX_KEYWORD_LENGTH,
  parseProductFiltersFromQuery,
  type ProductFilters,
} from '@/utils/productQuery'

describe('商品筛选 query 解析', () => {
  it('解析合法的 URL 筛选参数', () => {
    const filters = parseProductFiltersFromQuery({
      keyword: '  耳机  ',
      category_id: '2',
      min_price_cents: '1000',
      max_price_cents: '19900',
      sort: 'price_asc',
      page: '2',
      page_size: '40',
    })
    expect(filters).toEqual({
      keyword: '耳机',
      categoryId: 2,
      minPriceCents: 1000,
      maxPriceCents: 19900,
      sort: 'price_asc',
      page: 2,
      pageSize: 40,
    })
  })

  it('非法参数回落到默认值', () => {
    const filters = parseProductFiltersFromQuery({
      keyword: ['数组值'],
      category_id: 'abc',
      min_price_cents: '-1',
      max_price_cents: '1.5',
      sort: 'unknown',
      page: '0',
      page_size: '999',
    })
    expect(filters.keyword).toBe('数组值')
    expect(filters.categoryId).toBeNull()
    expect(filters.minPriceCents).toBeNull()
    expect(filters.maxPriceCents).toBeNull()
    expect(filters.sort).toBe('created_desc')
    expect(filters.page).toBe(1)
    expect(filters.pageSize).toBe(100)
  })

  it('超长关键词截断到后端上限 50 字符', () => {
    const filters = parseProductFiltersFromQuery({ keyword: 'a'.repeat(80) })
    expect(filters.keyword).toHaveLength(MAX_KEYWORD_LENGTH)
  })
})

const baseFilters: ProductFilters = {
  keyword: '',
  categoryId: null,
  minPriceCents: null,
  maxPriceCents: null,
  sort: 'created_desc',
  page: 1,
  pageSize: 20,
}

describe('商品列表查询参数映射（API-009）', () => {
  it('省略空筛选条件，仅保留分页与排序', () => {
    const params = buildProductListParams(baseFilters)
    expect(params).toEqual({ page: 1, page_size: 20, sort: 'created_desc' })
    expect('keyword' in params).toBe(false)
    expect('category_id' in params).toBe(false)
    expect('min_price_cents' in params).toBe(false)
    expect('max_price_cents' in params).toBe(false)
  })

  it('完整映射关键词、分类、价格区间与排序', () => {
    const params = buildProductListParams({
      keyword: '  蓝牙耳机  ',
      categoryId: 3,
      minPriceCents: 0,
      maxPriceCents: 50000,
      sort: 'price_desc',
      page: 2,
      pageSize: 12,
    })
    expect(params).toEqual({
      page: 2,
      page_size: 12,
      sort: 'price_desc',
      keyword: '蓝牙耳机',
      category_id: 3,
      min_price_cents: 0,
      max_price_cents: 50000,
    })
  })

  it('对页码与每页条数做边界规范化', () => {
    const params = buildProductListParams({
      ...baseFilters,
      page: 0,
      pageSize: 500,
      sort: 'price_asc',
    })
    expect(params.page).toBe(1)
    expect(params.page_size).toBe(100)
    expect(params.sort).toBe('price_asc')
  })
})

describe('筛选表单与筛选状态互转', () => {
  it('筛选状态转换为表单输入（分转元字符串）', () => {
    const form = filtersToForm({
      keyword: '咖啡',
      categoryId: 1,
      minPriceCents: 19900,
      maxPriceCents: 50000,
      sort: 'price_asc',
      page: 2,
      pageSize: 20,
    })
    expect(form).toEqual({
      keyword: '咖啡',
      categoryId: 1,
      minPriceYuan: '199.00',
      maxPriceYuan: '500.00',
      sort: 'price_asc',
    })
  })

  it('表单提交时把元价格转换为整数分并重置页码', () => {
    const result = formToFilters(
      {
        keyword: '  耳机 ',
        categoryId: 2,
        minPriceYuan: '99.5',
        maxPriceYuan: '199.99',
        sort: 'price_desc',
      },
      40,
    )
    expect(result).toEqual({
      ok: true,
      filters: {
        keyword: '耳机',
        categoryId: 2,
        minPriceCents: 9950,
        maxPriceCents: 19999,
        sort: 'price_desc',
        page: 1,
        pageSize: 40,
      },
    })
  })

  it('拦截非法价格与倒置价格区间', () => {
    const invalidMin = formToFilters(
      { keyword: '', categoryId: null, minPriceYuan: 'abc', maxPriceYuan: '', sort: 'created_desc' },
      20,
    )
    expect(invalidMin.ok).toBe(false)

    const inverted = formToFilters(
      { keyword: '', categoryId: null, minPriceYuan: '200', maxPriceYuan: '100', sort: 'created_desc' },
      20,
    )
    expect(inverted).toEqual({ ok: false, message: '最低价不能高于最高价' })
  })

  it('url query 生成省略默认值，并可与解析函数往返', () => {
    const emptyQuery = buildProductRouteQuery(baseFilters)
    expect(emptyQuery).toEqual({})

    const query = buildProductRouteQuery({
      keyword: '耳机',
      categoryId: 2,
      minPriceCents: 100,
      maxPriceCents: 20000,
      sort: 'price_asc',
      page: 3,
      pageSize: 40,
    })
    expect(query).toEqual({
      keyword: '耳机',
      category_id: '2',
      min_price_cents: '100',
      max_price_cents: '20000',
      sort: 'price_asc',
      page: '3',
      page_size: '40',
    })
    const roundTrip = parseProductFiltersFromQuery(query)
    expect(roundTrip).toEqual({
      keyword: '耳机',
      categoryId: 2,
      minPriceCents: 100,
      maxPriceCents: 20000,
      sort: 'price_asc',
      page: 3,
      pageSize: 40,
    })
  })
})
