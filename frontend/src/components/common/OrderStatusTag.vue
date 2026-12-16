<script setup lang="ts">
import { computed } from 'vue'
import { getOrderStatusLabel, getOrderStatusTagType } from '@/utils/orderStatus'

const props = defineProps<{
  status: string
}>()

const label = computed(() => getOrderStatusLabel(props.status))
const tagType = computed(() => getOrderStatusTagType(props.status))
</script>

<template>
  <el-tag :type="tagType" effect="light" round data-testid="order-status-tag">
    {{ label }}
  </el-tag>
</template>
