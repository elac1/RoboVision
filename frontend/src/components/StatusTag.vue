<script setup>
import { computed } from 'vue'

import { STATUS_META } from '@/utils/format'

const props = defineProps({
  status: { type: String, default: 'pending' },
})

const meta = computed(
  () => STATUS_META[props.status] || STATUS_META.pending,
)
</script>

<template>
  <span
    class="status-pill"
    :style="{ color: meta.color, backgroundColor: meta.bg }"
  >
    <span class="status-dot" :style="{ backgroundColor: meta.color }" />
    {{ meta.label }}
  </span>
</template>

