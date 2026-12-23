<script setup>
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { artilusText } from '../artilus/text.js'
import { loadCurated } from '../artilus/content.js'

const { locale } = useI18n()
const text = computed(() => artilusText[locale.value] || artilusText.en)
const catalog = ref(null)
onMounted(() => { loadCurated().then(data => { catalog.value = data }).catch(() => {}) })
const experiences = computed(() => [
  { step: '01', label: text.value.galleryStep, title: locale.value === 'zh' ? '步入展厅，走近名作' : 'Enter the museum. Meet the work.', body: locale.value === 'zh' ? '自由漫游、聚焦作品、完成观察任务。在一座可编辑的 Blender 美术馆中，观看有了方向和节奏。' : 'Walk through a real Blender museum, focus on a work and discover the questions within its composition.', image: '/artilus/assets/gallery-poster.png', url: '/experience/gallery', action: text.value.gallery, note: 'WASD · RAYCAST · GUIDED TOUR' },
  { step: '02', label: text.value.reimagineStep, title: locale.value === 'zh' ? '穿过画框，探索画境' : 'Step through the canvas.', body: locale.value === 'zh' ? '从二维名作到可探索的三维世界，沿着丝柏、村庄和星空，重新读懂空间与层次。' : 'Explore the spatial language of The Starry Night through cypress, village and sky, beyond the original frame.', image: '/artilus/assets/world-poster.png', url: '/experience/reimagine', action: text.value.reimagine, note: 'BLENDER GLB · 3D EXPLORATION' },
  { step: '03', label: text.value.animationStep, title: locale.value === 'zh' ? '让油画世界，开始讲故事' : 'Let the painted world tell its story.', body: locale.value === 'zh' ? '沿镜头穿行于同一画境，把一幅幅静止的观看变成有节奏的叙事。你的创作，可以继续下载与再编辑。' : 'Move through the same world with a cinematic camera, then download the actual render and editable source.', image: '/artilus/assets/world-sky.png', url: '/experience/animation', action: text.value.animation, note: 'REAL RENDER · SOURCE DOWNLOAD' },
])
</script>

<template>
  <main class="artilus-home">
    <section class="opening container">
      <div class="intro">
        <div class="eyebrow-line"><span class="signal"></span>ART INSPIRES LEARNING<span class="separator">/</span>{{ locale === 'zh' ? '交互式艺术教育' : 'INTERACTIVE ART LEARNING' }}</div>
        <h1>{{ locale === 'zh' ? '从观看一幅画，' : 'Step inside a painting.' }}<br /><span>{{ locale === 'zh' ? '到走进一个世界。' : 'Discover a new way to learn.' }}</span></h1>
        <p class="description">{{ locale === 'zh' ? catalog?.project.description_zh || 'Artilus 将艺术观察、三维探索与再创作连成一条学习旅程。这里不仅有作品可看，还有空间可走、问题可想、世界可创造。' : catalog?.project.description_en }}</p>
        <div class="actions">
          <router-link class="cta-main" to="/experience/gallery">{{ locale === 'zh' ? '开始自由漫游' : 'Explore the museum' }}<span>↗</span></router-link>
          <router-link class="cta-secondary" to="/experience/gallery?tour=1"><span class="play-icon">▷</span>{{ locale === 'zh' ? '跟随艺术导览' : 'Take the guided tour' }}</router-link>
        </div>
        <div class="provenance"><span class="mini-check">✓</span>{{ locale === 'zh' ? '真实 Blender 场景 · 真实交互 · 可下载源文件' : 'Real Blender scenes · Interactive experiences · Downloadable source' }}</div>
      </div>
      <router-link class="hero-visual" to="/experience/gallery" aria-label="Enter the Artilus museum">
        <img :src="catalog?.scenes.gallery.poster || '/artilus/assets/gallery-poster.png'" alt="Artilus Blender museum with classical artworks" />
        <div class="hero-caption"><span><i></i>ARTILUS MUSEUM</span><small>AN ORIGINAL BLENDER ENVIRONMENT</small></div>
        <div class="art-note"><span class="note-index">01 / 03</span><strong>{{ locale === 'zh' ? '每个视角，都是新的开始。' : 'Every viewpoint is a new beginning.' }}</strong><span class="note-arrow">↗</span></div>
      </router-link>
    </section>

    <section id="journey" class="journey container">
      <div class="section-heading">
        <div><span class="kicker">THE ARTILUS EXPERIENCE</span><h2>{{ locale === 'zh' ? '让好奇心，带你向前。' : 'Follow your curiosity.' }}</h2></div>
        <p>{{ locale === 'zh' ? '不是把名画变成一张背景图，而是把观看变成一次探索、一次提问、一段创作。三段体验，在同一条学习旅程里相遇。' : 'Not a backdrop for a masterpiece, but a journey of close looking, exploration and creation. Three connected ways to learn.' }}</p>
      </div>
      <div class="experience-cards">
        <router-link v-for="exp in experiences" :key="exp.step" class="experience-card" :to="exp.url">
          <div class="card-image"><img :src="exp.image" :alt="exp.title" loading="lazy" /><div class="card-number">{{ exp.step }}</div><span class="image-note">{{ exp.note }}</span></div>
          <div class="card-content"><span class="card-label">{{ exp.label }}</span><h3>{{ exp.title }}</h3><p>{{ exp.body }}</p><span class="card-action">{{ exp.action }} <i>↗</i></span></div>
        </router-link>
      </div>
    </section>

    <section class="learning-method container">
      <div class="method-copy"><span class="kicker">LEARNING BY ENTERING</span><h2>{{ locale === 'zh' ? '不止看见，更要去发现。' : 'More than seeing. A reason to discover.' }}</h2><p>{{ locale === 'zh' ? '当学习者有空间、有问题、有选择，名作就从不远处的图像，变成了可以亲自理解的世界。' : 'When learners have a space, a question and a choice, masterpieces become worlds they can actively understand.' }}</p><router-link to="/projects">{{ locale === 'zh' ? '查看背后的研究项目 →' : 'Explore the research collection →' }}</router-link></div>
        <ol class="method-steps">
          <li><span>01</span><div><small>OBSERVE / 观察</small><h3>{{ locale === 'zh' ? '停下来，找一找。' : 'Pause and look closely.' }}</h3><p>{{ locale === 'zh' ? '构图如何引导视线？颜色如何形成情绪？从一个具体的问题出发。' : 'How does composition guide the eye and color evoke emotion? Begin with one concrete question.' }}</p></div></li>
          <li><span>02</span><div><small>EXPLORE / 探索</small><h3>{{ locale === 'zh' ? '走几步，换个视角。' : 'Move and change your viewpoint.' }}</h3><p>{{ locale === 'zh' ? '在作品中移动、聚焦，从不同位置理解空间中的关系。' : 'Move through the work, focus on details and understand its relationships in space.' }}</p></div></li>
          <li><span>03</span><div><small>CREATE / 再创作</small><h3>{{ locale === 'zh' ? '把理解，变成表达。' : 'Turn understanding into expression.' }}</h3><p>{{ locale === 'zh' ? '变换镜头、组织空间、生成动画，为原作增添属于你的叙述。' : 'Change the camera, explore the space and author a new visual story.' }}</p></div></li>
        </ol>
    </section>

    <section class="closing-call container">
      <div class="closing-brand"><img src="/artilus/artilus-mark.svg" alt="" /><span>ARTILUS</span></div>
      <p>{{ locale === 'zh' ? '艺术启迪，螺旋生长。' : 'Art inspires learning.' }}</p>
      <h2>{{ locale === 'zh' ? '这一次，让我们走进画里。' : 'This time, enter the painting.' }}</h2>
      <router-link class="cta-main" to="/experience/gallery">{{ text.enter }}<span>↗</span></router-link>
      <div class="evidence"><span>{{ catalog?.artworks.length || 7 }} {{ locale === 'zh' ? '幅策展作品' : 'curated works' }}</span><span>6 {{ locale === 'zh' ? '章艺术导览' : 'guided chapters' }}</span><span>1 {{ locale === 'zh' ? '个可编辑画境' : 'editable painted world' }}</span></div>
    </section>
  </main>
</template>

<style scoped>
.artilus-home { padding-top: 120px; }
.opening { display: grid; grid-template-columns: .94fr 1.06fr; align-items: center; gap: 56px; padding-bottom: 72px; }
.eyebrow-line { display: flex; align-items: center; gap: 10px; color: var(--primary); font-size: 10px; font-weight: 600; letter-spacing: .11em; }
.signal { width: 6px; height: 6px; border-radius: 50%; background: var(--primary); }
.separator { opacity: .45; }
h1 { margin: 28px 0 26px; font-family: var(--font-display); font-size: clamp(40px, 5.1vw, 69px); font-weight: 630; line-height: 1.18; letter-spacing: -.058em; }
h1 > span { color: var(--primary); font-weight: 500; }
.description { max-width: 46ch; margin: 0; color: var(--text-dim); font-size: 15px; line-height: 1.95; }
.actions { display: flex; align-items: center; flex-wrap: wrap; gap: 22px; margin-top: 31px; }
.cta-main { display: inline-flex; align-items: center; justify-content: center; gap: 23px; min-height: 49px; padding: 10px 23px; border-radius: 9px; background: var(--artilus-coral); color: #fffaf2; font-size: 13px; font-weight: 650; box-shadow: 0 7px 20px rgba(240, 113, 82, .13); }
.cta-main:hover { text-decoration: none; transform: translateY(-2px); }
.cta-main > span { font-size: 19px; font-weight: 400; }
.cta-secondary { display: flex; align-items: center; gap: 9px; color: var(--text); font-size: 12px; }
.cta-secondary:hover { color: var(--primary); text-decoration: none; }
.play-icon { font-size: 20px; color: var(--primary); }
.provenance { display: flex; align-items: center; gap: 7px; margin-top: 27px; color: var(--text-faint); font-size: 10px; }
.mini-check { display: inline-flex; align-items: center; justify-content: center; width: 15px; height: 15px; border: 1px solid var(--line); border-radius: 50%; color: var(--primary); font-size: 10px; }
.hero-visual { position: relative; display: block; min-height: 485px; overflow: hidden; border: 1px solid rgba(133,180,174,.2); border-radius: 12px 12px 85px 12px; background: var(--artilus-deep); box-shadow: 0 20px 65px rgba(9,35,43,.17); }
.hero-visual > img { width: 100%; height: 100%; min-height: 485px; position: absolute; inset: 0; object-fit: cover; transition: transform 1.2s ease; }
.hero-visual::after { content: ''; position: absolute; inset: 0; background: linear-gradient(180deg, rgba(8,27,35,.03) 40%, rgba(8,27,35,.7)); pointer-events: none; }
.hero-visual:hover { text-decoration: none; }
.hero-visual:hover > img { transform: scale(1.027); }
.hero-caption { position: absolute; top: 22px; left: 25px; z-index: 2; display: flex; flex-direction: column; gap: 5px; color: #eff4e6; }
.hero-caption > span { display: flex; align-items: center; gap: 7px; font-size: 10px; letter-spacing: .14em; }
.hero-caption i { width: 5px; height: 5px; border-radius: 50%; background: #40c0b3; }
.hero-caption small { color: #c2d5cd; font-size: 8px; letter-spacing: .08em; }
.art-note { position: absolute; left: 25px; right: 25px; bottom: 27px; z-index: 2; display: flex; align-items: center; gap: 15px; color: #f7f3ea; }
.note-index { color: #b6d2c7; font-size: 9px; font-family: var(--font-mono); }
.art-note strong { margin-right: auto; font-size: 16px; font-weight: 500; }
.note-arrow { display: flex; align-items: center; justify-content: center; width: 37px; height: 37px; border: 1px solid rgba(247,243,234,.35); border-radius: 50%; color: #f7f3ea; font-size: 18px; }
.journey { padding: 52px 0 57px; border-top: 1px solid var(--line-soft); }
.section-heading { display: flex; align-items: end; justify-content: space-between; gap: 45px; margin-bottom: 28px; }
.kicker { color: var(--secondary); font-size: 9px; letter-spacing: .16em; }
.section-heading h2, .method-copy h2 { margin: 13px 0 0; font-size: clamp(27px, 3.2vw, 37px); font-weight: 620; line-height: 1.35; letter-spacing: -.035em; }
.section-heading > p { max-width: 48ch; margin: 0; color: var(--text-dim); font-size: 12px; line-height: 1.9; }
.experience-cards { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 21px; }
.experience-card { overflow: hidden; border: 1px solid var(--line-soft); border-radius: 13px; background: var(--surface-low); color: var(--text); }
.experience-card:hover { text-decoration: none; transform: translateY(-6px); box-shadow: var(--shadow-hover); }
.card-image { position: relative; aspect-ratio: 16/10; overflow: hidden; background: var(--artilus-deep); }
.card-image > img { width: 100%; height: 100%; object-fit: cover; transition: transform .7s; }
.experience-card:hover .card-image > img { transform: scale(1.045); }
.card-number { position: absolute; top: 13px; left: 13px; padding: 5px 8px; border: 1px solid rgba(250,245,227,.3); border-radius: 5px; background: rgba(17,43,51,.5); -webkit-backdrop-filter: blur(4px); backdrop-filter: blur(4px); color: #f5f2dc; font-family: var(--font-mono); font-size: 10px; }
.image-note { position: absolute; left: 15px; bottom: 13px; color: #e1eadf; font-family: var(--font-mono); font-size: 8px; letter-spacing: .05em; text-shadow: 0 1px 5px #0b2028; }
.card-content { padding: 22px 23px 21px; }
.card-label { color: var(--secondary); font-size: 9px; font-weight: 600; letter-spacing: .065em; }
.card-content h3 { margin: 11px 0; font-family: var(--font-display); font-size: 22px; font-weight: 620; letter-spacing: -.025em; }
.card-content p { min-height: 57px; margin: 0 0 21px; color: var(--text-dim); font-size: 12px; line-height: 1.9; }
.card-action { display: flex; align-items: center; justify-content: space-between; color: var(--primary); font-size: 12px; font-weight: 650; }
.card-action i { font-size: 20px; font-style: normal; font-weight: 400; }
.learning-method { display: grid; grid-template-columns: .95fr 1.05fr; gap: 80px; padding: 55px 0 70px; }
.method-copy > p { max-width: 37ch; margin: 20px 0 25px; color: var(--text-dim); font-size: 13px; line-height: 1.9; }
.method-copy > a { color: var(--primary); font-size: 12px; }
.method-steps { display: flex; flex-direction: column; margin: 0; padding: 0; list-style: none; }
.method-steps li { display: flex; gap: 22px; padding: 18px 0; border-bottom: 1px solid var(--line-soft); }
.method-steps li:first-child { padding-top: 3px; }
.method-steps li > span { padding-top: 5px; color: var(--text-faint); font-family: var(--font-mono); font-size: 10px; }
.method-steps small { color: var(--primary); font-size: 9px; letter-spacing: .08em; }
.method-steps h3 { margin: 6px 0 7px; font-size: 18px; font-weight: 600; }
.method-steps p { margin: 0; color: var(--text-dim); font-size: 12px; line-height: 1.8; }
.closing-call { display: flex; align-items: center; flex-direction: column; padding: 57px 48px 66px; margin-bottom: 25px; border-radius: 16px; background: var(--artilus-deep); color: #f7f3ea; text-align: center; }
.closing-brand { display: flex; align-items: center; gap: 13px; color: #f7f3ea; }
.closing-brand img { width: 32px; height: 32px; }
.closing-brand > span { font-size: 15px; letter-spacing: .09em; }
.closing-call > p { margin: 23px 0 7px; color: #91c3be; font-size: 11px; }
.closing-call > h2 { margin: 8px 0 24px; font-size: clamp(27px, 4vw, 41px); letter-spacing: -.04em; font-weight: 600; }
.evidence { display: flex; gap: 40px; margin-top: 28px; color: #9fbfba; font-size: 10px; }
@media (max-width: 1100px) { .opening { gap: 32px; } h1 { font-size: 43px; } .hero-visual, .hero-visual > img { min-height: 440px; } .learning-method { gap: 45px; } .section-heading > p { max-width: 42ch; } }
@media (max-width: 900px) { .opening { grid-template-columns: 1fr; gap: 35px; } .intro { max-width: 640px; } h1 { font-size: clamp(42px, 7vw, 61px); } .hero-visual, .hero-visual > img { min-height: 470px; max-height: 570px; } .hero-visual { border-radius: 12px 12px 60px; } .section-heading { display: block; } .section-heading > p { margin-top: 17px; } .card-content { padding: 18px; } .card-content h3 { font-size: 19px; } .card-content p { min-height: 70px; } }
@media (max-width: 710px) { .artilus-home { padding-top: 108px; } .experience-cards { grid-template-columns: 1fr; gap: 20px; } .experience-card { display: grid; grid-template-columns: 1fr 1fr; } .card-image { height: 100%; } .card-content p { min-height: 0; } .learning-method { grid-template-columns: 1fr; gap: 25px; } .closing-call { padding: 42px 23px 46px; } .evidence { gap: 15px; } }
@media (max-width: 540px) { .opening { gap: 29px; padding-bottom: 53px; } .eyebrow-line { font-size: 8px; } h1 { margin-top: 22px; font-size: 39px; line-height: 1.28; } .description { font-size: 13px; } .actions { gap: 18px; margin-top: 26px; } .cta-main { font-size: 12px; padding: 10px 18px; } .cta-secondary { font-size: 11px; } .provenance { font-size: 9px; } .hero-visual, .hero-visual > img { min-height: 350px; } .hero-visual { border-radius: 10px 10px 45px; } .art-note { left: 18px; right: 18px; bottom: 19px; } .art-note strong { font-size: 12px; } .hero-caption { top: 18px; left: 18px; } .experience-card { display: block; } .card-image { height: auto; } .card-content h3 { font-size: 22px; } .journey { padding-block: 38px; } .learning-method { padding-block: 35px; } .method-copy h2 { font-size: 29px; } .evidence { flex-wrap: wrap; justify-content: center; gap: 13px; font-size: 9px; } }
@media (prefers-reduced-motion: reduce) { .hero-visual > img { transition: none; } }
</style>
