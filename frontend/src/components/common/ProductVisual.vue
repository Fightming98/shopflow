<script setup lang="ts">
import { computed, type Component } from 'vue'
import {
  Apple,
  BatteryCharging,
  BookOpen,
  Coffee,
  Dumbbell,
  Flame,
  Footprints,
  Headphones,
  Package,
  Shirt,
  Watch,
} from 'lucide-vue-next'

/**
 * 商品视觉占位组件。
 * 后端商品数据没有图片字段，也不存在图片上传接口；
 * 这里使用 CSS 图形与分类图标作为「商品示意图」，不冒充真实商品图片。
 */
const props = withDefaults(
  defineProps<{
    name: string
    productId: number
    size?: 'sm' | 'md' | 'lg'
  }>(),
  { size: 'md' },
)

// 根据商品名称关键词匹配语义图标，未命中时使用通用包裹图标。
const ICON_RULES: Array<[RegExp, Component]> = [
  [/耳机|蓝牙|headphone/i, Headphones],
  [/手表|watch/i, Watch],
  [/充电|电源|移动电源/i, BatteryCharging],
  [/t恤|T恤|衣|服/, Shirt],
  [/鞋/, Footprints],
  [/咖啡|茶|豆/, Coffee],
  [/红枣|食品|坚果|生鲜|果/, Apple],
  [/香薰|蜡烛|家居|灯/, Flame],
  [/书|python|编程|文具/i, BookOpen],
  [/运动|户外|健身/, Dumbbell],
]

const icon = computed<Component>(() => {
  for (const [pattern, component] of ICON_RULES) {
    if (pattern.test(props.name)) return component
  }
  return Package
})

// 根据商品 ID 稳定选择配色，保证同一商品每次渲染视觉一致。
const paletteClass = computed(() => `palette-${Math.abs(props.productId) % 6}`)
const sizeClass = computed(() => `size-${props.size}`)
</script>

<template>
  <div
    class="product-visual"
    :class="[paletteClass, sizeClass]"
    role="img"
    :aria-label="`${name} 商品示意图`"
  >
    <div class="visual-orb visual-orb-a" aria-hidden="true"></div>
    <div class="visual-orb visual-orb-b" aria-hidden="true"></div>
    <component :is="icon" class="visual-icon" :stroke-width="1.5" aria-hidden="true" />
    <span class="visual-caption">示意图</span>
  </div>
</template>

<style scoped>
.product-visual {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  aspect-ratio: 4 / 3;
  border-radius: 12px;
  overflow: hidden;
  isolation: isolate;
}

.size-sm {
  aspect-ratio: 1 / 1;
  border-radius: 10px;
}

.visual-icon {
  position: relative;
  z-index: 1;
  width: 34%;
  max-width: 72px;
  height: auto;
  color: var(--visual-fg);
  opacity: 0.92;
}

.size-sm .visual-icon {
  width: 42%;
}

.visual-orb {
  position: absolute;
  border-radius: 50%;
  background: var(--visual-orb);
  z-index: 0;
}

.visual-orb-a {
  width: 55%;
  aspect-ratio: 1;
  top: -18%;
  right: -8%;
}

.visual-orb-b {
  width: 34%;
  aspect-ratio: 1;
  bottom: -12%;
  left: -6%;
  opacity: 0.8;
}

.visual-caption {
  position: absolute;
  right: 8px;
  bottom: 7px;
  z-index: 2;
  font-size: 10px;
  line-height: 1;
  color: var(--visual-fg);
  opacity: 0.55;
  letter-spacing: 0.04em;
}

.palette-0 {
  --visual-bg: #eef4ff;
  --visual-fg: #1d4ed8;
  --visual-orb: #dbe7ff;
}

.palette-1 {
  --visual-bg: #effaf5;
  --visual-fg: #0f766e;
  --visual-orb: #cff1e4;
}

.palette-2 {
  --visual-bg: #fff7ed;
  --visual-fg: #c2410c;
  --visual-orb: #ffe4c7;
}

.palette-3 {
  --visual-bg: #f5f3ff;
  --visual-fg: #6d28d9;
  --visual-orb: #e6defd;
}

.palette-4 {
  --visual-bg: #fdf2f8;
  --visual-fg: #be185d;
  --visual-orb: #fbd6e7;
}

.palette-5 {
  --visual-bg: #f0fdfa;
  --visual-fg: #0e7490;
  --visual-orb: #cffaf4;
}

.product-visual {
  background: var(--visual-bg);
}
</style>
