<script setup>
/** ProjectCard — 项目卡: 编号母题 + 主题色光晕, 点击进详情页。 */
import { useI18n } from 'vue-i18n'

const props = defineProps({
  project: { type: Object, required: true },
  index: { type: Number, required: true },
  big: { type: Boolean, default: false },
})

const { t, locale } = useI18n()
</script>

<template>
  <router-link
    class="cell"
    :class="{ big }"
    :to="`/project/${project.id}`"
    :style="{ '--accent': project.accent }"
  >
    <span class="idx">{{ String(index + 1).padStart(2, '0') }}</span>
    <span class="name">{{ locale === 'zh' ? project.name_zh : project.name_en }}</span>
    <span class="tagline">{{ locale === 'zh' ? project.tagline_zh : project.tagline_en }}</span>
    <span class="cat">{{ t(`projects.${project.category}`) }}</span>
    <span class="glow"></span>
  </router-link>
</template>

<style scoped>
.cell {
  position: relative;
  display: flex; flex-direction: column; align-items: flex-start; gap: 6px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--card);
  color: var(--text);
  padding: 22px 22px 18px;
  cursor: pointer;
  text-align: left;
  overflow: hidden;
  text-decoration: none;
  transition: transform 0.25s, border-color 0.25s, background 0.25s, box-shadow 0.25s;
}
.cell:hover {
  transform: translateY(-3px);
  border-color: color-mix(in srgb, var(--accent) 55%, var(--line));
  background: var(--card-hover);
  box-shadow: var(--shadow);
  text-decoration: none;
}
.glow {
  position: absolute; inset: 0;
  background: radial-gradient(240px 130px at 85% 0%, color-mix(in srgb, var(--accent) 16%, transparent), transparent 70%);
  opacity: 0;
  transition: opacity 0.3s;
  pointer-events: none;
}
.cell:hover .glow { opacity: 1; }
.idx {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--accent);
  letter-spacing: 0.14em;
}
.name {
  font-family: var(--font-display);
  font-size: 19px;
  font-weight: 600;
  letter-spacing: 0.02em;
}
.cell.big .name { font-size: clamp(22px, 2.6vw, 30px); }
.tagline {
  font-size: 12.5px;
  color: var(--text-dim);
  line-height: 1.55;
}
.cell.big .tagline { font-size: 14px; }
.cat {
  margin-top: auto;
  padding-top: 10px;
  font-size: 11px;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--text-faint);
}
</style>
