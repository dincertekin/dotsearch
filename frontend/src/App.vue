<script setup>
import { useDark, useToggle } from '@vueuse/core'
import { Moon, Sun } from '@lucide/vue'
import Logo from './components/Logo.vue'
import SearchBox from './components/SearchBox.vue'
import SearchResults from './components/SearchResults.vue'
import { useSearch } from './useSearch'

const isDark = useDark()
const toggleDark = useToggle(isDark)
const { query, data, error, go } = useSearch()
</script>

<template>
  <div class="flex min-h-dvh flex-col">
    <!-- On phones the search box moves to a row of its own -->
    <header
      class="flex flex-wrap items-center gap-x-8 gap-y-3 px-4 py-4 sm:px-8"
      :class="query && 'border-b border-gray-300 dark:border-gray-700'"
    >
      <a v-if="query" href="/" class="shrink-0 rounded" @click.exact.prevent="go('')">
        <Logo class="h-8 w-auto" />
      </a>
      <SearchBox v-if="query" :query="query" class="order-last max-w-2xl sm:order-none sm:flex-1" @search="go" />
      <button
        type="button"
        :aria-label="isDark ? 'Use light mode' : 'Use dark mode'"
        class="ml-auto grid size-11 shrink-0 cursor-pointer place-items-center rounded-full hover:bg-gray-100 dark:hover:bg-gray-800"
        @click="toggleDark()"
      >
        <component :is="isDark ? Sun : Moon" class="size-6" aria-hidden="true" />
      </button>
    </header>

    <main v-if="!query" class="flex grow flex-col items-center gap-10 px-4 pt-[18vh] pb-16">
      <h1><Logo class="h-auto w-64 sm:w-96" /></h1>
      <SearchBox large query="" class="max-w-2xl" @search="go" />
    </main>

    <!-- Lines up with the text in the search box -->
    <main v-else class="w-full max-w-4xl px-4 py-6 sm:pr-8 sm:pl-57">
      <p v-if="error" role="alert" class="text-lg text-red-800 dark:text-red-300">{{ error }}</p>
      <SearchResults v-else-if="data" :data="data" :query="query" @page="go(query, $event)" />
      <p v-else class="text-lg text-gray-700 dark:text-gray-300">Searching…</p>
    </main>
  </div>
</template>
