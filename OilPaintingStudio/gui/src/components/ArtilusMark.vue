<script setup>
defineProps({
  size: { type: Number, default: 32 },
  decorative: { type: Boolean, default: true },
})
</script>

<template>
  <img
    class="artilus-mark-image"
    src="/brand/artilus/artilus-mark.png"
    :width="size"
    :height="size"
    :alt="decorative ? '' : 'Artilus'"
    :aria-hidden="decorative ? 'true' : undefined"
    :role="decorative ? undefined : 'img'"
  />
</template>

<style scoped>
.artilus-mark-image { display: block; flex: none; object-fit: contain; }
</style>
