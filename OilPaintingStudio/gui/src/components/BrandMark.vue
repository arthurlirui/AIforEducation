<script setup>
defineProps({
  size: { type: Number, default: 32 },
  decorative: { type: Boolean, default: true },
})
</script>

<template>
  <svg
    xmlns="http://www.w3.org/2000/svg"
    :width="size"
    :height="size"
    viewBox="0 0 256 256"
    fill="none"
    shape-rendering="geometricPrecision"
    focusable="false"
    :aria-hidden="decorative ? 'true' : undefined"
    :role="decorative ? undefined : 'img'"
    :aria-label="decorative ? undefined : 'Canvas3D'"
    style="flex:none"
  >
    <g data-part="orbit" stroke="var(--brand-orbit)" stroke-linecap="round" stroke-linejoin="round">
      <path d="M34 114C10 163 39 207 94 224C151 241 215 194 221 143C225 117 215 90 203 76" stroke-width="9" />
      <path d="M195 59 214 65 204 83Z" fill="var(--brand-orbit)" stroke-width="2" />
    </g>

    <g stroke="var(--brand-outline)" stroke-linejoin="round" stroke-width="7">
      <path d="M45 75 57 65 166 35 154 45Z" fill="var(--brand-top)" />
      <path d="M154 45 166 35 199 161 187 171Z" fill="var(--brand-side)" />
      <path d="M78 201 90 191 199 161 187 171Z" fill="var(--brand-bottom)" />
      <path data-part="canvas" d="M45 75 154 45 187 171 78 201Z" fill="var(--brand-canvas)" />
    </g>

    <path
      data-part="paint"
      d="M79 143C97 119 121 107 151 104C130 113 116 127 110 145C127 137 140 139 154 148C132 146 112 158 97 176Z"
      fill="var(--brand-stroke)"
    />

    <g fill="var(--brand-orbit)" stroke="var(--brand-node)" stroke-width="3">
      <circle cx="32" cy="145" r="6" />
      <circle cx="83" cy="218" r="6" />
      <circle cx="221" cy="146" r="6" />
    </g>
  </svg>
</template>
