import { createPinia } from 'pinia'

/** 全局唯一的 Pinia 实例，main.ts 与路由守卫共享 */
export const pinia = createPinia()
export default pinia
