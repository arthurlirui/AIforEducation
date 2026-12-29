<script setup>
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { artilusText } from '../artilus/text.js'
import { artistLabel, artworkLabel, loadCurated } from '../artilus/content.js'
import VideoMotionLab from '../components/VideoMotionLab.vue'
import HomeWorldDemo from '../components/artilus/HomeWorldDemo.vue'
import { REDUCED_MOTION } from '../three/engine.js'

const { locale } = useI18n()
const text = computed(() => artilusText[locale.value] || artilusText.en)
const catalog = ref(null)
const catalogUnavailable = ref(false)

const description = computed(() => {
  if (catalog.value) {
    return locale.value === 'zh' ? catalog.value.project.description_zh : catalog.value.project.description_en
  }
  return locale.value === 'zh'
    ? 'Artilus 将艺术观察、三维探索与再创作连成一条学习旅程。这里不仅有作品可看，还有空间可走、问题可想、世界可创造。'
    : 'Artilus connects close looking, spatial exploration and creative reinterpretation in one interactive learning journey.'
})
const catalogNotice = computed(() => locale.value === 'zh'
  ? '策展信息暂时无法载入，三段艺术体验仍可直接进入。'
  : 'Curated details are temporarily unavailable. All three art experiences remain open.')
const featuredArtworks = computed(() => {
  const ids = ['starry-night', 'mona-lisa', 'lady-ermine']
  return ids.map(id => catalog.value?.artworks.find(art => art.id === id)).filter(Boolean)
})
// kind: link 静态海报跳转 / world 内嵌三维交互演示 / video 内嵌真实渲染 flyover 视频
const experiences = computed(() => [
  { step: '01', kind: 'link', label: text.value.galleryStep, title: locale.value === 'zh' ? '步入展厅，走近名作' : 'Enter the museum. Meet the work.', body: locale.value === 'zh' ? '自由漫游、聚焦作品、完成观察任务。在一座可编辑的 Blender 美术馆中，观看有了方向和节奏。' : 'Walk through a real Blender museum, focus on a work and discover the questions within its composition.', image: '/artilus/assets/gallery-poster.png', url: '/experience/gallery', action: text.value.gallery, note: 'WASD · RAYCAST · GUIDED TOUR' },
  { step: '02', kind: 'world', label: text.value.reimagineStep, title: locale.value === 'zh' ? '穿过画框，探索画境' : 'Step through the canvas.', body: locale.value === 'zh' ? '从二维名作到可探索的三维世界，沿着丝柏、村庄和星空，重新读懂空间与层次。' : 'Explore the spatial language of The Starry Night through cypress, village and sky, beyond the original frame.', image: '/artilus/assets/world-expanded.png', url: '/experience/reimagine', action: text.value.reimagine, note: 'BLENDER GLB · LIVE 3D DEMO' },
  { step: '03', kind: 'video', label: text.value.animationStep, title: locale.value === 'zh' ? '让油画世界，开始讲故事' : 'Let the painted world tell its story.', body: locale.value === 'zh' ? '沿镜头穿行于同一画境，把一幅幅静止的观看变成有节奏的叙事。你的创作，可以继续下载与再编辑。' : 'Move through the same world with a cinematic camera, then download the actual render and editable source.', image: '/artilus/assets/world-sky.png', url: '/experience/animation', action: text.value.animation, note: 'REAL RENDER · SOURCE DOWNLOAD' },
])
const reducedMotion = REDUCED_MOTION
const methods = computed(() => [
  { number: '01', label: 'OBSERVE / 观察', title: locale.value === 'zh' ? '停下来，找一找。' : 'Pause and look closely.', body: locale.value === 'zh' ? '构图如何引导视线？颜色如何形成情绪？从一个具体的问题出发。' : 'How do composition and color guide the eye and evoke emotion? Begin with one concrete question.' },
  { number: '02', label: 'EXPLORE / 探索', title: locale.value === 'zh' ? '走几步，换个视角。' : 'Move and change your viewpoint.', body: locale.value === 'zh' ? '在作品中移动、聚焦，从不同位置理解空间中的关系。' : 'Move through the work, focus on details and understand their relationships in space.' },
  { number: '03', label: 'CREATE / 再创作', title: locale.value === 'zh' ? '把理解，变成表达。' : 'Turn understanding into expression.', body: locale.value === 'zh' ? '变换镜头、组织空间、生成动画，为原作增添属于你的叙述。' : 'Change the camera, explore the space and author a new visual story.' },
])

function experienceImage(exp) {
  return exp.step === '01' && featuredArtworks.value.length ? featuredArtworks.value[0].image : exp.image
}
function experienceAlt(exp) {
  return exp.step === '01' && featuredArtworks.value.length ? artworkLabel(featuredArtworks.value[0], locale.value) : exp.title
}

onMounted(async () => {
  document.title = 'Artilus · AI for Art and Education'
  try { catalog.value = await loadCurated() }
  catch { catalogUnavailable.value = true }
})
</script>

<template>
  <main class="artilus-home">
    <section class="opening" aria-labelledby="home-title">
      <div class="opening-inner container">
        <div class="intro">
          <p class="eyebrow-line"><span class="signal"></span>AI FOR ART AND EDUCATION<span class="separator">/</span>{{ locale === 'zh' ? '交互式艺术教育' : 'ART · LEARNING · EXPLORATION' }}</p>
          <h1 id="home-title" class="home-brand-name">
            <img src="/artilus/artilus-oil-wordmark.svg" width="953" height="393" alt="" fetchpriority="high" decoding="async" />
            <span class="home-brand-text">Artilus</span>
          </h1>
          <p class="hero-tagline">{{ locale === 'zh' ? '从观看一幅画，' : 'Step inside a painting.' }}<span>{{ locale === 'zh' ? '到走进一个世界。' : 'Discover a new way to learn.' }}</span></p>
          <p class="description">{{ description }}</p>
          <div class="actions">
            <router-link class="cta-main" to="/experience/gallery">{{ locale === 'zh' ? '开始自由漫游' : 'Explore the museum' }}<span aria-hidden="true">↗</span></router-link>
            <router-link class="cta-secondary" to="/experience/gallery?tour=1"><span class="play-icon" aria-hidden="true">▷</span>{{ locale === 'zh' ? '跟随艺术导览' : 'Take the guided tour' }}</router-link>
          </div>
          <p class="provenance"><span class="mini-check" aria-hidden="true">✓</span>{{ locale === 'zh' ? '真实 Blender 场景 · 真实交互 · 可下载源文件' : 'Real Blender scenes · Interactive experiences · Downloadable source' }}</p>
        </div>

        <figure class="hero-art">
          <router-link class="hero-visual" to="/experience/gallery" aria-label="Enter the Artilus museum">
            <img :src="catalog?.scenes.gallery.poster || '/artilus/assets/gallery-poster.png'" alt="Artilus Blender museum with classical artworks" width="1600" height="900" fetchpriority="high" decoding="async" />
          </router-link>
          <figcaption class="hero-caption">
            <div><span class="caption-index">01 / ARTILUS MUSEUM</span><strong>{{ locale === 'zh' ? '一座可以走进去的美术馆' : 'A museum you can step inside' }}</strong></div>
            <span class="scene-credit">{{ locale === 'zh' ? '原创 Blender 场景' : 'Original Blender environment' }}</span>
          </figcaption>
        </figure>
      </div>

      <dl class="hero-facts container">
        <div><dt>{{ locale === 'zh' ? '策展作品' : 'Curated works' }}</dt><dd>{{ catalog?.artworks.length ?? '—' }} <small>{{ locale === 'zh' ? '幅原作' : 'paintings' }}</small></dd></div>
        <div><dt>{{ locale === 'zh' ? '艺术导览' : 'Guided tour' }}</dt><dd>6 <small>{{ locale === 'zh' ? '章节' : 'chapters' }}</small></dd></div>
        <div><dt>{{ locale === 'zh' ? '可编辑画境' : 'Editable world' }}</dt><dd>1 <small>{{ locale === 'zh' ? '个三维世界' : '3D environment' }}</small></dd></div>
        <div><dt>{{ locale === 'zh' ? '可租展位' : 'Rentable booths' }}</dt><dd>8 <small>{{ locale === 'zh' ? '个展厅展位' : 'gallery booths' }}</small></dd></div>
      </dl>
    </section>

    <section id="journey" class="experience-band">
      <div class="container">
        <header class="section-intro">
          <div><p class="section-index">01 / THE ARTILUS EXPERIENCE</p><h2>{{ locale === 'zh' ? '让好奇心，带你向前。' : 'Follow your curiosity.' }}</h2></div>
          <p>{{ locale === 'zh' ? '不是把名画变成一张背景图，而是把观看变成一次探索、一次提问、一段创作。三段体验，在同一条学习旅程里相遇。' : 'Not a backdrop for a masterpiece, but a journey of close looking, exploration and creation. Three connected ways to learn.' }}</p>
        </header>

        <div class="experience-list">
          <article v-for="(exp, index) in experiences" :key="exp.step" class="experience-item" :class="{ reverse: index % 2 }">
            <figure class="experience-visual">
              <HomeWorldDemo v-if="exp.kind === 'world'" :model="catalog?.scenes.world.model || '/artilus/assets/world.glb'" :poster="catalog?.scenes.world.poster || exp.image" />
              <video v-else-if="exp.kind === 'video'" class="experience-video" :poster="exp.image" :aria-label="exp.title" muted loop playsinline controls preload="metadata" :autoplay="!reducedMotion">
                <source :src="catalog?.scenes.world.webm || '/artilus/assets/starry-world.webm'" type="video/webm" />
                <source :src="catalog?.scenes.world.video || '/artilus/assets/starry-world.mp4'" type="video/mp4" />
              </video>
              <router-link v-else :to="exp.url" :aria-label="`${exp.action}: ${exp.title}`">
                <img :src="experienceImage(exp)" :alt="experienceAlt(exp)" width="1600" height="900" loading="lazy" decoding="async" />
              </router-link>
              <figcaption><span>{{ exp.note }}</span><span>{{ locale === 'zh' ? (exp.kind === 'video' ? '真实渲染示例' : '交互体验') : (exp.kind === 'video' ? 'Real render example' : 'Interactive experience') }}</span></figcaption>
            </figure>
            <div class="experience-copy">
              <p class="chapter-number">{{ exp.step }}</p>
              <p class="chapter-kicker">{{ exp.label }}</p>
              <h3>{{ exp.title }}</h3>
              <p class="chapter-description">{{ exp.body }}</p>
              <router-link class="text-link" :to="exp.url">{{ exp.action }}<span aria-hidden="true">↗</span></router-link>
            </div>
          </article>
        </div>
      </div>
    </section>

    <section class="collection-band" aria-labelledby="collection-title">
      <div class="container">
        <header class="section-intro">
          <div><p class="section-index">02 / CURATED WORKS</p><h2 id="collection-title">{{ locale === 'zh' ? '从一幅原作，开始观看。' : 'Begin with the original.' }}</h2></div>
          <p>{{ locale === 'zh' ? '先停下来，看画面本身。再从笔触、色彩和空间出发，走进一个新的画境。' : 'Pause with the paintings themselves, then discover a new dimension through their brushwork, color and spatial language.' }}</p>
        </header>

        <div v-if="featuredArtworks.length" class="collection-grid">
          <figure v-for="(art, index) in featuredArtworks" :key="art.id" class="art-card" :class="{ featured: index === 0 }">
            <div class="artwork-frame"><img :src="art.image" :alt="artworkLabel(art, locale)" loading="lazy" decoding="async" /></div>
            <figcaption>
              <h3>{{ artworkLabel(art, locale) }}</h3>
              <p class="art-artist">{{ artistLabel(art, locale) }}</p>
              <p class="art-collection">{{ art.collection }}</p>
            </figcaption>
          </figure>
        </div>
        <p v-else class="collection-notice" role="status">{{ catalogUnavailable ? catalogNotice : (locale === 'zh' ? '正在载入策展作品…' : 'Loading the curated works…') }}</p>
        <p v-if="catalogUnavailable && featuredArtworks.length" class="collection-notice" role="status">{{ catalogNotice }}</p>
        <router-link class="text-link collection-link" to="/experience/gallery">{{ locale === 'zh' ? '在展厅中观看这些作品' : 'See the collection inside the museum' }}<span aria-hidden="true">↗</span></router-link>
      </div>
    </section>

    <section class="method-band" aria-labelledby="method-title">
      <div class="container method-grid">
        <div class="method-copy">
          <p class="section-index">03 / LEARNING BY ENTERING</p>
          <h2 id="method-title">{{ locale === 'zh' ? '不止看见，更要去发现。' : 'More than seeing. A reason to discover.' }}</h2>
          <p>{{ locale === 'zh' ? '当学习者有空间、有问题、有选择，名作就从不远处的图像，变成了可以亲自理解的世界。' : 'When learners have a space, a question and a choice, masterpieces become worlds they can actively understand.' }}</p>
          <router-link class="text-link" to="/projects">{{ locale === 'zh' ? '查看背后的研究项目' : 'Explore the research collection' }}<span aria-hidden="true">→</span></router-link>
        </div>
        <ol class="method-steps">
          <li v-for="method in methods" :key="method.number">
            <span class="method-number">{{ method.number }}</span>
            <div><small>{{ method.label }}</small><h3>{{ method.title }}</h3><p>{{ method.body }}</p></div>
          </li>
        </ol>
      </div>
    </section>

    <section class="commerce-band" aria-labelledby="commerce-title">
      <div class="container">
        <header class="section-intro">
          <div><p class="section-index">04 / BEYOND THE GALLERY</p><h2 id="commerce-title">{{ locale === 'zh' ? '让艺术被看见，也被带走。' : 'Make art seen — and taken further.' }}</h2></div>
          <p>{{ locale === 'zh' ? '在原有观察、探索与再创作之上，Artilus 增加三条真实可操作的应用路径：把作品带入展厅交易，用高清细节理解笔触，再把一件作品变成三维、短视频与日常周边。' : 'On top of looking, exploring and re-creating, Artilus adds three working paths: bring work into the gallery market, read brushwork in close detail, and turn one artwork into 3D, short video and everyday objects.' }}</p>
        </header>

        <div class="commerce-grid">
          <article class="commerce-card">
            <figure class="commerce-media">
              <img src="/artilus/paintings/starry-night.jpg" :alt="locale === 'zh' ? '展厅交易：入驻作品与购买' : 'Gallery market: guest booths and purchase'" loading="lazy" decoding="async" />
              <span class="commerce-no">01</span>
            </figure>
            <div class="commerce-copy">
              <p class="chapter-kicker">BOOTH RENTAL · ARTWORK MARKET</p>
              <h3>{{ locale === 'zh' ? '把作品挂进美术馆，遇见买家' : 'Hang your work in the museum. Meet buyers.' }}</h3>
              <p>{{ locale === 'zh' ? '选择一个真实展位，上传自己的作品并支付租金，它就会出现在三维展厅的墙上；买家可下单购买实体原作，卖家填写物流，买家确认收货。演示环境使用沙盒支付，不产生真实扣款。' : 'Choose a real booth, upload your work and pay rent — it appears on the 3D gallery wall. Buyers order the physical original, sellers add tracking, buyers confirm delivery. Payments are sandboxed in this demo.' }}</p>
              <router-link class="text-link" to="/experience/market">{{ locale === 'zh' ? '进入展位交易' : 'Open the booth market' }}<span aria-hidden="true">↗</span></router-link>
            </div>
          </article>

          <article class="commerce-card">
            <figure class="commerce-media">
              <img src="/artilus/scans/starry-night-sky-vortex.jpg" :alt="locale === 'zh' ? '高清扫描：笔触细节观察' : 'Close looking: brushwork detail'" loading="lazy" decoding="async" />
              <span class="commerce-no">02</span>
            </figure>
            <div class="commerce-copy">
              <p class="chapter-kicker">CLOSE LOOKING · ART EDUCATION</p>
              <h3>{{ locale === 'zh' ? '在放大镜下，重新学会读画' : 'Learn to read a painting under the lens.' }}</h3>
              <p>{{ locale === 'zh' ? '七幅馆藏图像的细节展：支持深度缩放、三处热点导读与 3× 增强裁切，配合艺术教育卡片、术语表与观察问题。明确标注增强方式与原始像素，不把数字放大冒充馆藏扫描。' : 'A detail exhibition of seven collection works: deep zoom, three guided hotspots and 3x enhanced crops, paired with art-education cards, vocabulary and looking questions. Enhancement and source pixels are stated honestly.' }}</p>
              <router-link class="text-link" to="/experience/scan">{{ locale === 'zh' ? '进入高清扫描展' : 'Enter the close-looking show' }}<span aria-hidden="true">↗</span></router-link>
            </div>
          </article>

          <article class="commerce-card">
            <figure class="commerce-media">
              <img src="/artilus/assets/world-sky.png" :alt="locale === 'zh' ? '创变工坊：三维、短视频与周边' : 'Remix Studio: 3D, short video and merch'" loading="lazy" decoding="async" />
              <span class="commerce-no">03</span>
            </figure>
            <div class="commerce-copy">
              <p class="chapter-kicker">REMIX STUDIO · SOCIAL PUBLISHING</p>
              <h3>{{ locale === 'zh' ? '一件作品，变成三维、短片与周边' : 'One work becomes 3D, short video and merch.' }}</h3>
              <p>{{ locale === 'zh' ? '用本地算法把画面明度变成可导出的 GLB 浮雕，把名画节奏录成 9:16 WebM 短视频，再生成六种艺术周边样机；发布中心整理文案、话题与平台入口，并记录真实的分享动作。' : 'Turn luminance into exportable GLB relief, record a 9:16 WebM short from a painting’s rhythm, compose six merch mockups, then organise captions, hashtags and platform entry points with a real share audit.' }}</p>
              <router-link class="text-link" to="/experience/studio">{{ locale === 'zh' ? '进入创变工坊' : 'Open Remix Studio' }}<span aria-hidden="true">↗</span></router-link>
            </div>
          </article>
        </div>
      </div>
    </section>

    <section class="motion-band" aria-label="Motion lab">
      <div class="container">
        <VideoMotionLab />
      </div>
    </section>

    <section class="closing-call container">
      <div class="closing-brand"><img src="/artilus/artilus-oil-mark.svg" width="38" height="38" alt="" /><span>ARTILUS</span></div>
      <p class="closing-kicker">{{ locale === 'zh' ? '艺术启迪，螺旋生长。' : 'Art inspires learning.' }}</p>
      <h2>{{ locale === 'zh' ? '这一次，让我们走进画里。' : 'This time, enter the painting.' }}</h2>
      <router-link class="cta-main" to="/experience/gallery">{{ text.enter }}<span aria-hidden="true">↗</span></router-link>
    </section>
  </main>
</template>

<style scoped>
.artilus-home { background: var(--bg); color: var(--text); }
.opening { padding: 130px 0 32px; background: radial-gradient(ellipse at 76% 16%, rgba(148, 201, 189, .1), transparent 56%), var(--artilus-deep); color: var(--artilus-shell); }
.opening-inner { display: grid; grid-template-columns: minmax(0, .8fr) minmax(0, 1.2fr); align-items: center; gap: 64px; }
.intro { max-width: 480px; }
.eyebrow-line { display: flex; align-items: center; flex-wrap: wrap; gap: 9px; margin: 0; color: #b7d0c8; font-size: 11px; font-weight: 550; letter-spacing: .065em; }
.signal { width: 5px; height: 5px; flex: none; border-radius: 50%; background: var(--artilus-aqua); }
.separator { opacity: .45; }
.home-brand-name { width: min(100%, 390px); margin: 23px 0 18px; line-height: 0; }
.home-brand-name img { display: block; width: 100%; height: auto; filter: brightness(0) invert(1); }
.home-brand-text { position: absolute; width: 1px; height: 1px; margin: -1px; padding: 0; overflow: hidden; clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; border: 0; }
.hero-tagline { max-width: 25ch; margin: 0 0 21px; color: var(--artilus-aqua); font-size: clamp(21px, 2.1vw, 30px); font-weight: 400; letter-spacing: -.025em; line-height: 1.45; }
.hero-tagline > span { display: block; }
.description { max-width: 46ch; margin: 0; color: #c9d8d0; font-size: 14px; line-height: 1.95; }
.actions { display: flex; align-items: center; flex-wrap: wrap; gap: 23px; margin-top: 29px; }
.cta-main { display: inline-flex; align-items: center; justify-content: center; gap: 28px; min-height: 48px; padding: 11px 22px; border-radius: 3px; background: var(--artilus-coral-action); color: #fffaf2; font-size: 13px; font-weight: 650; transition: background-color var(--duration-short), transform var(--duration-short); }
.cta-main:hover { background: var(--artilus-coral); text-decoration: none; transform: translateY(-1px); }
.cta-main > span { font-size: 18px; font-weight: 400; }
.cta-secondary { display: inline-flex; align-items: center; gap: 9px; min-height: 44px; border-bottom: 1px solid transparent; color: var(--artilus-shell); font-size: 13px; }
.cta-secondary:hover { border-bottom-color: var(--artilus-aqua); color: var(--artilus-aqua); text-decoration: none; }
.play-icon { color: var(--artilus-aqua); font-size: 20px; }
.provenance { display: flex; align-items: center; gap: 8px; margin: 24px 0 0; color: #a9c3b9; font-size: 11px; }
.mini-check { display: inline-flex; align-items: center; justify-content: center; width: 15px; height: 15px; flex: none; border: 1px solid #749990; border-radius: 50%; color: #c6dacf; font-size: 10px; }
.hero-art { min-width: 0; margin: 0; }
.hero-visual { display: block; overflow: hidden; aspect-ratio: 16 / 10; border: 1px solid rgba(200, 176, 124, .5); background: #0b2028; box-shadow: 0 22px 55px rgba(4, 21, 27, .24); }
.hero-visual > img { display: block; width: 100%; height: 100%; object-fit: cover; transition: transform .35s ease; }
.hero-visual:hover > img { transform: scale(1.012); }
.hero-caption { display: flex; justify-content: space-between; align-items: start; gap: 20px; padding-top: 17px; color: #b8ccc4; font-size: 11px; }
.hero-caption > div { display: flex; flex-direction: column; gap: 6px; }
.caption-index { font-family: var(--font-mono); font-size: 10px; }
.hero-caption strong { color: var(--artilus-shell); font-family: var(--font-editorial); font-size: 18px; font-weight: 400; line-height: 1.35; }
.scene-credit { flex: none; text-align: right; }
.hero-facts { display: grid; grid-template-columns: repeat(4, 1fr); gap: 26px; margin-top: 37px; padding-top: 18px; border-top: 1px solid rgba(183, 203, 197, .23); }
.commerce-band { padding: 74px 0 70px; background: linear-gradient(180deg, var(--bg) 0%, var(--surface-low) 100%); }
.motion-band { padding-top: 56px; }
.commerce-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 24px; }
.commerce-card { display: flex; flex-direction: column; overflow: hidden; border: 1px solid var(--line-soft); background: var(--surface-lowest); transition: transform var(--duration-short), box-shadow var(--duration-short); }
.commerce-card:hover { transform: translateY(-3px); box-shadow: var(--shadow-hover); }
.commerce-media { position: relative; margin: 0; overflow: hidden; aspect-ratio: 16 / 10; background: var(--surface-low); }
.commerce-media img { display: block; width: 100%; height: 100%; object-fit: cover; transition: transform .4s ease; }
.commerce-card:hover .commerce-media img { transform: scale(1.03); }
.commerce-no { position: absolute; top: 12px; left: 12px; padding: 4px 9px; border-radius: 3px; background: rgba(7, 26, 32, .66); color: #f4f0d7; font-family: var(--font-mono); font-size: 10px; }
.commerce-copy { display: flex; flex-direction: column; flex: 1; padding: 24px 22px 22px; }
.commerce-copy h3 { margin: 10px 0 12px; font-family: var(--font-editorial); font-size: 24px; font-weight: 400; letter-spacing: -.025em; line-height: 1.28; }
.commerce-copy p { margin: 0 0 18px; color: var(--text-dim); font-size: 12.5px; line-height: 1.9; }
.commerce-copy .text-link { margin-top: auto; align-self: flex-start; }
.hero-facts dt { color: #afc8bf; font-size: 11px; }
.hero-facts dd { margin: 3px 0 0; color: var(--artilus-shell); font-family: var(--font-editorial); font-size: 23px; line-height: 1.25; }
.hero-facts small { font-family: var(--font-body); font-size: 11px; }
.experience-band { padding: 88px 0 60px; }
.section-intro { display: grid; grid-template-columns: minmax(0, 1.15fr) minmax(0, .85fr); align-items: end; gap: 52px; margin-bottom: 44px; padding-top: 17px; border-top: 1px solid var(--line); }
.section-index { margin: 0 0 14px; color: var(--secondary); font-size: 11px; letter-spacing: .08em; }
.section-intro h2, .method-copy h2 { margin: 0; font-family: var(--font-editorial); font-size: clamp(32px, 3.2vw, 45px); font-weight: 400; letter-spacing: -.035em; line-height: 1.25; }
.section-intro > p, .method-copy > p { max-width: 50ch; margin: 0; color: var(--text-dim); font-size: 14px; line-height: 1.95; }
.experience-item { display: grid; grid-template-columns: minmax(0, 1.16fr) minmax(0, 1fr); align-items: center; gap: 64px; padding: 43px 0; border-top: 1px solid var(--line-soft); }
.experience-item.reverse { grid-template-columns: minmax(0, 1fr) minmax(0, 1.16fr); }
.experience-item.reverse .experience-visual { order: 2; }
.experience-visual { min-width: 0; margin: 0; }
.experience-visual > a { display: block; overflow: hidden; background: var(--surface-low); }
.experience-visual img { display: block; width: 100%; height: auto; aspect-ratio: 16 / 10; object-fit: cover; transition: transform .35s ease; }
.experience-visual > a:hover img { transform: scale(1.018); }
.experience-video { display: block; width: 100%; aspect-ratio: 16 / 10; object-fit: cover; background: var(--surface-low); }
.experience-visual figcaption { display: flex; justify-content: space-between; gap: 20px; padding: 13px 0 0; color: var(--text-faint); font-size: 11px; }
.experience-copy { max-width: 490px; }
.chapter-number { margin: 0 0 17px; color: var(--secondary); font-family: var(--font-editorial); font-size: 44px; line-height: 1; }
.chapter-kicker { margin: 0; color: var(--text-faint); font-size: 11px; }
.experience-copy h3 { margin: 11px 0 16px; font-family: var(--font-editorial); font-size: clamp(28px, 2.5vw, 37px); font-weight: 400; letter-spacing: -.035em; line-height: 1.28; }
.chapter-description { margin: 0 0 20px; color: var(--text-dim); font-size: 14px; line-height: 1.95; }
.text-link { display: inline-flex; align-items: center; gap: 14px; min-height: 44px; border-bottom: 1px solid currentcolor; color: var(--primary); font-size: 13px; font-weight: 600; }
.text-link:hover { color: var(--secondary); text-decoration: none; }
.text-link span { font-size: 17px; font-weight: 400; }
.collection-band { padding: 66px 0 72px; background: var(--surface-low); }
.collection-grid { display: grid; grid-template-columns: minmax(0, 1.35fr) minmax(0, .65fr); gap: 42px 48px; margin-top: 8px; }
.art-card { min-width: 0; margin: 0; }
.artwork-frame { display: flex; align-items: center; justify-content: center; height: 245px; padding: 14px; background: var(--artilus-pearl); }
.art-card.featured { grid-row: span 2; }
.art-card.featured .artwork-frame { height: 600px; }
.artwork-frame img { display: block; max-width: 100%; max-height: 100%; width: auto; height: auto; object-fit: contain; }
.art-card figcaption { padding: 16px 0 0; }
.art-card h3 { margin: 0 0 3px; font-family: var(--font-editorial); font-size: 25px; font-weight: 400; line-height: 1.25; }
.art-artist, .art-collection { margin: 0; color: var(--text-dim); font-size: 12px; line-height: 1.7; }
.art-collection { color: var(--text-faint); font-size: 11px; }
.collection-notice { margin: 32px 0; padding: 20px 0; border-block: 1px solid var(--line-soft); color: var(--text-dim); font-size: 14px; }
.collection-link { margin-top: 26px; }
.method-band { padding: 80px 0 65px; }
.method-grid { display: grid; grid-template-columns: minmax(0, .9fr) minmax(0, 1.1fr); gap: 80px; padding-top: 17px; border-top: 1px solid var(--line); }
.method-copy > p { margin: 24px 0 20px; }
.method-steps { display: flex; flex-direction: column; gap: 22px; margin: 0; padding: 0; list-style: none; }
.method-steps li { display: grid; grid-template-columns: 30px 1fr; gap: 20px; padding-bottom: 22px; border-bottom: 1px solid var(--line-soft); }
.method-number { padding-top: 5px; color: var(--secondary); font-family: var(--font-mono); font-size: 11px; }
.method-steps small { color: var(--primary); font-size: 10px; letter-spacing: .05em; }
.method-steps h3 { margin: 7px 0 8px; font-family: var(--font-editorial); font-size: 23px; font-weight: 400; line-height: 1.25; }
.method-steps p { margin: 0; color: var(--text-dim); font-size: 13px; line-height: 1.85; }
.closing-call { display: flex; align-items: center; flex-direction: column; margin-bottom: 43px; padding: 66px 32px 58px; background: var(--artilus-deep); color: var(--artilus-shell); text-align: center; }
.closing-brand { display: flex; align-items: center; gap: 13px; }
.closing-brand img { width: 38px; height: 38px; }
.closing-brand > span { font-size: 15px; letter-spacing: .09em; }
.closing-kicker { margin: 21px 0 0; color: #aac4bc; font-size: 12px; }
.closing-call h2 { margin: 14px 0 28px; font-family: var(--font-editorial); font-size: clamp(30px, 4vw, 45px); font-weight: 400; letter-spacing: -.035em; line-height: 1.25; }
@media (max-width: 1100px) {
  .opening-inner { gap: 38px; }
  .hero-caption { flex-direction: column; gap: 8px; }
  .scene-credit { text-align: left; }
  .experience-item, .experience-item.reverse { gap: 36px; }
  .collection-grid { gap: 32px; }
  .method-grid { gap: 45px; }
}
@media (max-width: 1080px) {
  .commerce-grid { grid-template-columns: 1fr; max-width: 720px; }
  .commerce-card { flex-direction: row; }
  .commerce-media { flex: 0 0 42%; aspect-ratio: auto; min-height: 240px; }
  .commerce-no { top: 12px; left: 12px; }
}
@media (max-width: 900px) {
  .opening-inner { grid-template-columns: 1fr; gap: 42px; }
  .intro { max-width: 640px; }
  .hero-art { max-width: 760px; }
  .hero-caption { flex-direction: row; }
  .section-intro { grid-template-columns: 1fr; gap: 22px; }
  .section-intro > p { max-width: 64ch; }
  .experience-item, .experience-item.reverse { grid-template-columns: 1fr; gap: 28px; }
  .experience-item.reverse .experience-visual { order: 0; }
  .experience-copy { max-width: 620px; }
  .collection-grid { grid-template-columns: minmax(0, 1.2fr) minmax(0, .8fr); gap: 28px; }
  .art-card.featured .artwork-frame { height: 550px; }
  .artwork-frame { height: 208px; }
  .method-grid { grid-template-columns: 1fr; gap: 37px; }
  .commerce-card { flex-direction: column; }
  .commerce-media { aspect-ratio: 16 / 10; min-height: 0; }
}
@media (max-width: 700px) {
  .opening { padding-top: 110px; }
  .experience-band, .collection-band, .method-band { padding-block: 50px; }
  .hero-facts { gap: 18px; }
}
@media (max-width: 540px) {
  .opening { padding-top: 108px; }
  .home-brand-name { width: min(100%, 300px); margin-top: 20px; }
  .hero-tagline { font-size: 24px; }
  .eyebrow-line { gap: 7px; font-size: 9px; }
  .description { font-size: 13px; }
  .actions { align-items: flex-start; flex-direction: column; gap: 14px; margin-top: 24px; }
  .cta-main { width: 100%; justify-content: space-between; }
  .cta-secondary { min-height: 44px; }
  .provenance { align-items: flex-start; font-size: 10px; line-height: 1.7; }
  .hero-visual { aspect-ratio: 4 / 3; }
  .hero-caption { flex-direction: column; gap: 9px; }
  .hero-caption strong { font-size: 17px; }
  .hero-facts { gap: 12px; margin-top: 27px; }
  .hero-facts dt { font-size: 10px; }
  .hero-facts dd { font-size: 19px; }
  .hero-facts small { display: block; font-size: 9px; }
  .section-intro { margin-bottom: 32px; }
  .section-intro h2, .method-copy h2 { font-size: 32px; }
  .section-intro > p, .method-copy > p { font-size: 13px; }
  .experience-item { padding: 32px 0; }
  .experience-visual figcaption { align-items: flex-start; flex-direction: column; gap: 5px; font-size: 10px; }
  .chapter-number { font-size: 38px; }
  .experience-copy h3 { font-size: 29px; }
  .chapter-description { font-size: 13px; }
  .collection-grid { grid-template-columns: 1fr; gap: 32px; }
  .art-card.featured { grid-row: auto; }
  .art-card.featured .artwork-frame, .artwork-frame { height: 330px; }
  .art-card h3 { font-size: 24px; }
  .method-steps li { gap: 14px; }
  .closing-call { padding: 42px 24px; }
}
@media (prefers-reduced-motion: reduce) {
  .hero-visual > img, .experience-visual img, .commerce-media img { transition: none; }
  .hero-visual:hover > img, .experience-visual > a:hover img, .commerce-card:hover .commerce-media img { transform: none; }
  .commerce-card:hover { transform: none; }
}
</style>
