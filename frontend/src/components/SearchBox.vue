<script setup>
import { computed, onMounted, onUnmounted, ref, useId, watch } from 'vue'
import { Search } from '@lucide/vue'
import { useSuggestions } from '../useSuggestions'

const props = defineProps({ query: String, large: Boolean })
const emit = defineEmits(['search'])

const input = ref(null)
const listId = useId()
const typed = ref(props.query) // what the person wrote
const active = ref(-1) // the suggestion chosen with the arrow keys
const { suggestions, load, close } = useSuggestions()

const open = computed(() => suggestions.value.length > 0)
const text = computed(() => suggestions.value[active.value] ?? typed.value)

watch(() => props.query, (query) => {
  typed.value = query
  hide()
})

function hide() {
  active.value = -1
  close()
}

function onInput(event) {
  typed.value = event.target.value
  active.value = -1
  load(typed.value)
}

function search(query) {
  if (!query.trim()) return
  typed.value = query
  hide()
  input.value.blur()
  emit('search', query)
}

// Goes through the suggestions and back to what was typed (-1)
function move(step) {
  if (!open.value) return load(typed.value)
  const count = suggestions.value.length + 1
  active.value = ((active.value + 1 + step + count) % count) - 1
}

function onKeydown(event) {
  if (event.isComposing) return
  if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
    event.preventDefault()
    move(event.key === 'ArrowDown' ? 1 : -1)
  } else if (event.key === 'Escape' && open.value) {
    event.preventDefault()
    hide()
  }
}

// Press '/' anywhere to start typing
function focusOnSlash(event) {
  if (event.key === '/' && !event.ctrlKey && !event.metaKey && document.activeElement !== input.value) {
    event.preventDefault()
    input.value.select()
  }
}
onMounted(() => {
  window.addEventListener('keydown', focusOnSlash)
  if (props.large) input.value.focus()
})
onUnmounted(() => window.removeEventListener('keydown', focusOnSlash))
</script>

<template>
  <form role="search" class="relative w-full" @submit.prevent="search(text)">
    <input
      ref="input"
      :value="text"
      type="text"
      name="q"
      maxlength="200"
      autocomplete="off"
      autocapitalize="off"
      spellcheck="false"
      enterkeyhint="search"
      placeholder="Search your pages"
      role="combobox"
      aria-label="Search"
      aria-autocomplete="list"
      :aria-expanded="open"
      :aria-controls="listId"
      :aria-activedescendant="active >= 0 ? `${listId}-${active}` : undefined"
      class="w-full rounded-full border-2 border-gray-400 bg-white placeholder:text-gray-600 hover:border-gray-500 focus:border-ink focus:outline-none dark:border-gray-500 dark:bg-night-raised dark:placeholder:text-gray-400 dark:hover:border-gray-400 dark:focus:border-white"
      :class="large ? 'h-16 pr-18 pl-7 text-xl' : 'h-13 pr-15 pl-5 text-lg'"
      @input="onInput"
      @keydown="onKeydown"
      @blur="hide"
    />
    <button
      type="submit"
      aria-label="Search"
      class="absolute grid cursor-pointer place-items-center rounded-full bg-dot text-white hover:bg-dot-strong"
      :class="large ? 'top-2 right-2 size-12' : 'top-1.5 right-1.5 size-10'"
    >
      <Search :class="large ? 'size-6' : 'size-5'" :stroke-width="2.75" aria-hidden="true" />
    </button>

    <!-- mousedown.prevent keeps the focus in the input, so blur doesn't close the list before the click -->
    <ul
      v-show="open"
      :id="listId"
      role="listbox"
      aria-label="Suggestions"
      class="absolute inset-x-0 top-full z-10 mt-2 overflow-hidden rounded-3xl border-2 border-gray-300 bg-white py-2 shadow-lg dark:border-gray-600 dark:bg-night-raised"
      @mousedown.prevent
    >
      <li
        v-for="(suggestion, i) in suggestions"
        :id="`${listId}-${i}`"
        :key="suggestion"
        role="option"
        :aria-selected="i === active"
        class="flex min-h-11 cursor-pointer items-center gap-3 px-5 py-2 text-lg leading-snug"
        :class="i === active ? 'bg-gray-200 dark:bg-gray-700' : 'hover:bg-gray-100 dark:hover:bg-gray-800'"
        @click="search(suggestion)"
      >
        <Search class="size-5 shrink-0 text-gray-600 dark:text-gray-400" aria-hidden="true" />
        <span class="min-w-0 break-words">{{ suggestion }}</span>
      </li>
    </ul>
  </form>
</template>
