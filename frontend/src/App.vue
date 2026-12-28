<script setup>
import { useDark, useToggle } from '@vueuse/core'
import { Moon, Sun } from '@lucide/vue'
import SearchBox from './components/SearchBox.vue'
import SearchResults from './components/SearchResults.vue'
import { useSearch } from './useSearch'

const isDark = useDark()
const toggleDark = useToggle(isDark)
const { query, data, error, go } = useSearch()
</script>

<template>
  <div class="flex min-h-screen flex-col bg-white text-gray-900 dark:bg-gray-950 dark:text-gray-100">
    <header class="border-b border-gray-100 p-4 dark:border-gray-800/60">
      <div class="mx-auto flex max-w-6xl items-center gap-4">
        <template v-if="query">
          <a
            href="/"
            class="shrink-0 text-2xl font-black tracking-tight text-blue-600 hover:opacity-80 dark:text-blue-400"
            @click.exact.prevent="go('')"
          >
            dotsearch
          </a>
          <SearchBox :query="query" class="max-w-2xl" @search="go" />
        </template>
        <button
          type="button"
          aria-label="Toggle dark mode"
          class="ml-auto shrink-0 cursor-pointer rounded-full p-3 text-gray-500 hover:bg-gray-100 dark:text-gray-400 dark:hover:bg-gray-800"
          @click="toggleDark()"
        >
          <Sun v-if="isDark" class="h-6 w-6" />
          <Moon v-else class="h-6 w-6" />
        </button>
      </div>
    </header>

    <main class="mx-auto flex w-full max-w-6xl grow flex-col px-4">
      <div v-if="!query" class="-mt-16 flex grow flex-col items-center justify-center">
        <h1 class="mb-8 text-5xl font-black tracking-tight text-blue-600 sm:text-7xl dark:text-blue-400">
          dotsearch
        </h1>
        <SearchBox large query="" class="max-w-xl" @search="go" />
      </div>

      <div v-else class="py-6">
        <p v-if="error" role="alert" class="text-red-600 dark:text-red-400">{{ error }}</p>
        <SearchResults v-else-if="data" :data="data" :query="query" @page="go(query, $event)" />
        <p v-else class="text-gray-500 dark:text-gray-400">Searching…</p>
      </div>
    </main>
  </div>
</template>
