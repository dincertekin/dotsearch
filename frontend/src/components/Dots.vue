<script setup>
defineProps({ moving: Boolean })
</script>

<template>
  <!-- The dot of the logo, three times -->
  <span class="inline-flex items-center gap-1.5" aria-hidden="true">
    <span
      v-for="i in 3"
      :key="i"
      class="size-2.5 rounded-full bg-dot"
      :class="moving && 'motion-safe:animate-hop'"
      :style="{ animationDelay: `${i * 0.12}s` }"
    />
  </span>
</template>
