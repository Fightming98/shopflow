/** 购物车行（API-015/016/017） */
export interface CartItem {
  id: number
  product_id: number
  product_name: string
  unit_price_cents: number
  quantity: number
  subtotal_cents: number
  available: boolean
}

/** 购物车汇总（total 仅统计 available=true 的行，由后端计算） */
export interface CartResponse {
  items: CartItem[]
  total_quantity: number
  total_amount_cents: number
}

export interface AddCartItemPayload {
  product_id: number
  quantity: number
}

export interface UpdateCartItemPayload {
  quantity: number
}
