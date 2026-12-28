<script setup>
import { onMounted, onUnmounted, ref, watch } from 'vue'
import { Search } from '@lucide/vue'

const props = defineProps({ query: String, large: Boolean })
const emit = defineEmits(['search'])

const text = ref(props.query)
const input = ref(null)
watch(() => props.query, (query) => (text.value = query))

function submit() {
  if (!text.value.trim()) return
  input.value.blur()
  emit('search', text.value)
}

// Press '/' anywhere to start typing
function focusOnSlash(event) {
  if (event.key === '/' && !event.ctrlKey && !event.metaKey && document.activeElement !== input.value) {
    event.preventDefault()
    input.value.select()
  }
}
onMounted(() => window.addEventListener('keydown', focusOnSlash))
onUnmounted(() => window.removeEventListener('keydown', focusOnSlash))
</script>

<template>
  <form role="search" class="relative w-full" @submit.prevent="submit">
    <input
      ref="input"
      v-model="text"
      type="text"
      name="q"
      maxlength="200"
      autocomplete="off"
      aria-label="Search"
      :autofocus="large"
      :placeholder="large ? 'Search your pages (press / to focus)' : 'Search'"
      class="w-full rounded-full border border-gray-300 shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500 dark:border-gray-700 dark:bg-gray-900"
      :class="large ? 'px-6 py-4 pr-14 text-base' : 'px-5 py-2.5 pr-12 text-sm'"
    />
    <button
      type="submit"
      aria-label="Submit search"
      class="absolute right-2 top-1/2 -translate-y-1/2 cursor-pointer rounded-full p-2 text-gray-500 hover:text-blue-500 dark:text-gray-400"
    >
      <Search :class="large ? 'h-5 w-5' : 'h-4 w-4'" />
    </button>
  </form>
</template>
