<script setup>
import { computed } from 'vue'
import { ChevronLeft, ChevronRight } from '@lucide/vue'
import Dots from './Dots.vue'

const props = defineProps({ page: Number, last: Number, loading: Boolean })
defineEmits(['page'])

// Up to five page numbers around the current one
const pages = computed(() => {
  const first = Math.max(1, Math.min(props.page - 2, props.last - 4))
  return Array.from({ length: Math.min(5, props.last) }, (_, i) => first + i)
})
const button = 'grid h-11 min-w-11 cursor-pointer place-items-center rounded-full px-2 font-semibold'
</script>

<template>
  <nav aria-label="Result pages" class="flex flex-wrap items-center gap-1">
    <Dots class="mr-3" :moving="loading" />
    <button
      v-if="page > 1"
      type="button"
      aria-label="Previous page"
      :class="[button, 'hover:bg-gray-100 dark:hover:bg-gray-800']"
      @click="$emit('page', page - 1)"
    >
      <ChevronLeft class="size-5" aria-hidden="true" />
    </button>
    <button
      v-for="number in pages"
      :key="number"
      type="button"
      :aria-label="`Page ${number}`"
      :aria-current="number === page ? 'page' : undefined"
      :class="[
        button,
        number === page ? 'bg-dot-strong text-white' : 'hover:bg-gray-100 dark:hover:bg-gray-800',
        Math.abs(number - page) > 1 && 'max-sm:hidden', // keeps it on one line on phones
      ]"
      @click="$emit('page', number)"
    >
      {{ number }}
    </button>
    <button
      v-if="page < last"
      type="button"
      aria-label="Next page"
      :class="[button, 'hover:bg-gray-100 dark:hover:bg-gray-800']"
      @click="$emit('page', page + 1)"
    >
      <ChevronRight class="size-5" aria-hidden="true" />
    </button>
  </nav>
</template>
