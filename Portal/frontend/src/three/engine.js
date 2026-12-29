/**
 * ThreeDemo — 共享引擎基座。
 * 约定 (照抄仓库 ArtRealm3D/HistorySandbox 惯例):
 *   - dpr 上限 2, antialias, alpha
 *   - ResizeObserver 自适应容器
 *   - start/stop 可被 IntersectionObserver 反复调用; dispose 释放全部 GPU 资源
 *   - prefers-reduced-motion 时只渲染一帧
 */
import * as THREE from 'three'

export const REDUCED_MOTION =
  typeof matchMedia !== 'undefined' && matchMedia('(prefers-reduced-motion: reduce)').matches

export function disposeObject(root) {
  root.traverse((obj) => {
    if (obj.geometry) obj.geometry.dispose()
    const mats = Array.isArray(obj.material) ? obj.material : obj.material ? [obj.material] : []
    for (const m of mats) {
      for (const key of Object.keys(m)) {
        const v = m[key]
        if (v && v.isTexture) v.dispose()
      }
      m.dispose()
    }
  })
}

export class ThreeDemo {
  /**
   * @param {HTMLElement} container
   */
  constructor(container, options = {}) {
    this.container = container
    this.options = options
    this.disposed = false
    this._raf = null
    this._clock = new THREE.Clock()

    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true })
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
    this.renderer.setSize(container.clientWidth || 1, container.clientHeight || 1)
    container.appendChild(this.renderer.domElement)

    this.scene = new THREE.Scene()
    this.camera = new THREE.PerspectiveCamera(
      50, (container.clientWidth || 1) / (container.clientHeight || 1), 0.1, 500,
    )

    this._ro = new ResizeObserver(() => this.resize())
    this._ro.observe(container)

    // 子类在 setup 里填 scene/camera; update(dt) 每帧调用
    this.setup()
    this.resize()
  }

  /* 子类覆写 */
  setup() {}
  update(_dt) {}

  resize() {
    const w = this.container.clientWidth || 1
    const h = this.container.clientHeight || 1
    this.renderer.setSize(w, h)
    this.camera.aspect = w / h
    this.camera.updateProjectionMatrix()
  }

  start() {
    if (this.disposed) return
    this._clock.getDelta() // 丢弃停摆期间累积的时间
    // 先渲染一帧: 快速滚动立即可见, 隐藏页 (rAF 节流) 也有内容
    this.update(0.016)
    this.renderer.render(this.scene, this.camera)
    if (REDUCED_MOTION && !this.options.keepInteractiveRendering) return
    if (this._raf !== null) return
    const loop = () => {
      if (this.disposed) return
      const dt = Math.min(this._clock.getDelta(), 0.05) // delta 封顶防跳帧
      this.update(dt)
      this.renderer.render(this.scene, this.camera)
      this._raf = requestAnimationFrame(loop)
    }
    this._raf = requestAnimationFrame(loop)
  }

  stop() {
    if (this._raf !== null) {
      cancelAnimationFrame(this._raf)
      this._raf = null
    }
  }

  dispose() {
    this.stop()
    this.disposed = true
    this._ro?.disconnect()
    disposeObject(this.scene)
    this.renderer.dispose()
    // 防 WebGL context 配额耗尽 (HistorySandbox 惯例)
    this.renderer.forceContextLoss?.()
    this.renderer.domElement.remove()
  }
}
