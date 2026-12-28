<script setup>
import { computed } from 'vue'

const props = defineProps({ data: Object, query: String })
defineEmits(['page'])

// Show /ışık instead of /%C4%B1%C5%9F%C4%B1k
function readable(url) {
  try {
    return decodeURI(url)
  } catch {
    return url
  }
}

const lastPage = computed(() => Math.ceil(props.data.total / props.data.page_size))
</script>

<template>
  <div v-if="data.results.length" class="max-w-2xl">
    <p class="mb-6 text-xs text-gray-500 dark:text-gray-400">
      {{ data.total.toLocaleString('en') }} {{ data.total === 1 ? 'result' : 'results' }}
    </p>

    <article v-for="result in data.results" :key="result.url" class="mb-6">
      <a :href="result.url" class="group block">
        <span class="mb-0.5 block truncate text-xs text-gray-500 dark:text-gray-400">{{ readable(result.url) }}</span>
        <h2 class="text-xl font-medium text-blue-700 group-hover:underline dark:text-blue-400">
          {{ result.title }}
        </h2>
      </a>
      <p class="mt-1 line-clamp-3 text-sm leading-relaxed break-words text-gray-600 dark:text-gray-300">
        <template v-for="(part, i) in result.snippet" :key="i">
          <strong v-if="part.match" class="text-gray-900 dark:text-white">{{ part.text }}</strong>
          <template v-else>{{ part.text }}</template>
        </template>
      </p>
    </article>

    <nav v-if="lastPage > 1" aria-label="Result pages" class="mt-10 flex items-center gap-4 text-sm">
      <button
        type="button"
        class="page-button"
        :disabled="data.page <= 1"
        @click="$emit('page', data.page - 1)"
      >
        Previous
      </button>
      <span class="text-gray-500 dark:text-gray-400">Page {{ data.page }} of {{ lastPage }}</span>
      <button
        type="button"
        class="page-button"
        :disabled="data.page >= lastPage"
        @click="$emit('page', data.page + 1)"
      >
        Next
      </button>
    </nav>
  </div>

  <div v-else class="py-12 text-gray-500 dark:text-gray-400">
    <p class="mb-1 text-lg font-medium">No results for "{{ query }}"</p>
    <p class="text-sm">Try other words, or crawl more pages.</p>
  </div>
</template>

<style scoped>
@reference "../style.css";

.page-button {
  @apply cursor-pointer rounded-full border border-gray-300 px-4 py-2 hover:bg-gray-100 disabled:cursor-default disabled:opacity-40 dark:border-gray-700 dark:hover:bg-gray-800;
}
</style>
