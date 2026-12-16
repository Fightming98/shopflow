import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import {
  addCartItem,
  clearCart as clearCartApi,
  deleteCartItem,
  getCart,
  updateCartItem,
} from '@/api/cart'
import type { CartItem, CartResponse } from '@/types/cart'

/**
 * 购物车状态管理。
 * 所有金额、数量合计与可购买标记均以后端 GET /cart 返回为准，
 * 任何增删改操作成功后重新拉取购物车，不在前端自行推算金额或库存。
 */
export const useCartStore = defineStore('cart', () => {
  const cart = ref<CartResponse | null>(null)
  const loading = ref(false)
  const mutating = ref(false)
  const loaded = ref(false)

  const items = computed<CartItem[]>(() => cart.value?.items ?? [])
  const totalQuantity = computed(() => cart.value?.total_quantity ?? 0)
  const totalAmountCents = computed(() => cart.value?.total_amount_cents ?? 0)
  const unavailableItems = computed(() => items.value.filter((item) => !item.available))
  const hasUnavailableItems = computed(() => unavailableItems.value.length > 0)

  async function fetchCart(): Promise<CartResponse> {
    loading.value = true
    try {
      const data = await getCart()
      cart.value = data
      loaded.value = true
      return data
    } finally {
      loading.value = false
    }
  }

  async function addItem(productId: number, quantity: number): Promise<CartItem> {
    mutating.value = true
    try {
      const item = await addCartItem({ product_id: productId, quantity })
      await fetchCart()
      return item
    } finally {
      mutating.value = false
    }
  }

  async function updateItem(itemId: number, quantity: number): Promise<CartItem> {
    mutating.value = true
    try {
      const item = await updateCartItem(itemId, { quantity })
      await fetchCart()
      return item
    } finally {
      mutating.value = false
    }
  }

  async function removeItem(itemId: number): Promise<void> {
    mutating.value = true
    try {
      await deleteCartItem(itemId)
      await fetchCart()
    } finally {
      mutating.value = false
    }
  }

  async function clearAll(): Promise<void> {
    mutating.value = true
    try {
      await clearCartApi()
      await fetchCart()
    } finally {
      mutating.value = false
    }
  }

  /** 退出登录或会话失效时清空本地购物车缓存，防止切换账号串数据 */
  function reset(): void {
    cart.value = null
    loaded.value = false
  }

  return {
    cart,
    items,
    loading,
    mutating,
    loaded,
    totalQuantity,
    totalAmountCents,
    unavailableItems,
    hasUnavailableItems,
    fetchCart,
    addItem,
    updateItem,
    removeItem,
    clearAll,
    reset,
  }
})
