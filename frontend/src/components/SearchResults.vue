<script setup>
import { computed } from 'vue'
import Pagination from './Pagination.vue'

const MAX_PAGE = 1000 // the API's limit

const props = defineProps({ data: Object, query: String, loading: Boolean })
defineEmits(['page'])

const lastPage = computed(() => Math.min(MAX_PAGE, Math.ceil(props.data.total / props.data.page_size)))

// Show example.com/ışık instead of https://example.com/%C4%B1%C5%9F%C4%B1k
function readable(url) {
  const address = url.replace(/^https?:\/\//, '').replace(/\/$/, '')
  try {
    return decodeURI(address)
  } catch {
    return address
  }
}
</script>

<template>
  <div v-if="data.results.length" class="flex flex-col gap-7">
    <p class="text-sm text-gray-600 dark:text-gray-400">
      {{ data.total.toLocaleString('en') }} {{ data.total === 1 ? 'result' : 'results' }}
    </p>

    <article v-for="result in data.results" :key="result.url">
      <a :href="result.url" class="group block">
        <span class="block truncate text-sm text-gray-600 dark:text-gray-400">{{ readable(result.url) }}</span>
        <h2 class="mt-0.5 text-xl leading-snug font-semibold break-words text-blue-800 underline-offset-4 group-hover:underline group-visited:text-purple-800 dark:text-blue-300 dark:group-visited:text-purple-300">
          {{ result.title }}
        </h2>
      </a>
      <p class="mt-1 line-clamp-4 leading-relaxed break-words text-gray-800 dark:text-gray-200">
        <template v-for="(part, i) in result.snippet" :key="i">
          <strong v-if="part.match" class="font-bold text-black dark:text-white">{{ part.text }}</strong>
          <template v-else>{{ part.text }}</template>
        </template>
      </p>
    </article>

    <Pagination v-if="lastPage > 1" :page="data.page" :last="lastPage" :loading="loading" @page="$emit('page', $event)" />
  </div>

  <div v-else-if="data.total">
    <p class="mb-2 text-xl font-semibold">There is no page {{ data.page }}</p>
    <button
      type="button"
      class="cursor-pointer text-blue-800 underline underline-offset-4 dark:text-blue-300"
      @click="$emit('page', 1)"
    >
      Go to the first page
    </button>
  </div>

  <div v-else>
    <p class="mb-2 text-xl font-semibold break-words">No results for "{{ query }}"</p>
    <p class="text-gray-700 dark:text-gray-300">Try other words, or crawl more pages.</p>
  </div>
</template>
