/**
 * DotSculptDemo — 3D 波点实验台 (DotArtKit 的三维延伸)。
 *
 * 四种模式, 把二维波点的三要素 (采样 / 密度-半径幂律 / 双峰配色) 升维:
 *   relief  2.5D 浮雕   — 深度即抬升: 密度场驱动的波点沿 +Y 位移 (DotArtDemo.fieldAt)
 *   sphere  表面波点    — Fibonacci 球面叶序 (vogel 的球面版) + 双峰半径
 *   cloud   体波点云    — 三维密度场拒绝采样, additive 混合, "越近越大"
 *   room    无限镜屋    — 草间弥生式: 波点壁纸 + 镜面墙 + 悬浮波点
 *
 * 交互: 拖拽环绕 (yaw + 高度), 指针射线扰动波点, 呼吸脉动; 模式/配色可切换。
 */
import * as THREE from 'three'
import { Reflector } from 'three/examples/jsm/objects/Reflector.js'
import { ThreeDemo, disposeObject } from './engine.js'
import { PALETTES, fieldAt } from '../demos/DotArtDemo.js'

export const SCULPT_MODES = ['relief', 'sphere', 'cloud', 'room']

// 各模式相机默认位 (dist 环绕半径 / height 视点高 / targetY 注视高 / autoSpeed 自转)
const CAMERA = {
  relief: { dist: 21, height: 13, targetY: 1.2, autoSpeed: 0.08 },
  sphere: { dist: 14.5, height: 4.5, targetY: 0, autoSpeed: 0.12 },
  cloud: { dist: 16, height: 5.5, targetY: 0, autoSpeed: 0.1 },
  room: { dist: 5.2, height: 2.4, targetY: 1.7, autoSpeed: 0.05 },
}

function makeDotTexture(palette, size = 512) {
  /** 草间式 horror-vacui 波点壁纸 (Canvas → texture)。 */
  const c = document.createElement('canvas')
  c.width = c.height = size
  const g = c.getContext('2d')
  g.fillStyle = palette.bg
  g.fillRect(0, 0, size, size)
  const gap = size / 9
  for (let y = gap / 2; y < size; y += gap) {
    for (let x = gap / 2; x < size; x += gap) {
      const big = Math.random() < 0.35
      const r = big ? gap * 0.34 : gap * 0.15
      g.fillStyle = palette.dots[big ? 0 : 1]
      g.beginPath()
      g.arc(x + (Math.random() - 0.5) * 4, y + (Math.random() - 0.5) * 4, r, 0, Math.PI * 2)
      g.fill()
    }
  }
  const tex = new THREE.CanvasTexture(c)
  tex.colorSpace = THREE.SRGBColorSpace
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping
  return tex
}

export class DotSculptDemo extends ThreeDemo {
  constructor(container) {
    super(container)
    this.mode = 'relief'
    this.palette = PALETTES[0]
    this.group = null
    this.dots = []          // { pos, normal?, r, phase, colorIndex }
    this.mesh = null        // InstancedMesh
    this._t = 0

    this.orbit = { angle: 0.55, dragging: false, lastX: 0, lastY: 0, lift: 0 }
    this.pointer = { ndc: new THREE.Vector2(-9, -9), active: false }
    this._ray = new THREE.Raycaster()
    this._hit = new THREE.Vector3()
    this._m = new THREE.Matrix4()
    this._q = new THREE.Quaternion()
    this._v = new THREE.Vector3()
    this._s = new THREE.Vector3()
    this._tmp = new THREE.Vector3()
    this._closest = new THREE.Vector3()

    this._onDown = (e) => {
      this.orbit.dragging = true
      this.orbit.lastX = e.clientX
      this.orbit.lastY = e.clientY
    }
    this._onUp = () => { this.orbit.dragging = false }
    this._onMove = (e) => {
      const r = container.getBoundingClientRect()
      this.pointer.ndc.set(
        ((e.clientX - r.left) / r.width) * 2 - 1,
        -((e.clientY - r.top) / r.height) * 2 + 1,
      )
      this.pointer.active = true
      if (this.orbit.dragging) {
        this.orbit.angle -= (e.clientX - this.orbit.lastX) * 0.006
        this.orbit.lift = Math.max(
          -1, Math.min(1, this.orbit.lift + (e.clientY - this.orbit.lastY) * 0.008),
        )
        this.orbit.lastX = e.clientX
        this.orbit.lastY = e.clientY
      }
    }
    this._onLeave = () => { this.pointer.active = false; this.orbit.dragging = false }
    container.addEventListener('pointerdown', this._onDown)
    container.addEventListener('pointermove', this._onMove)
    container.addEventListener('pointerleave', this._onLeave)
    window.addEventListener('pointerup', this._onUp)

    this.setMode('relief')
  }

  static get modes() { return SCULPT_MODES }
  static get palettes() { return PALETTES }

  setup() {
    this.camera.position.set(0, 13, 21)
    this.camera.lookAt(0, 1.2, 0)
    this.ambient = new THREE.AmbientLight(0xffffff, 0.75)
    this.key = new THREE.DirectionalLight(0xffffff, 1.6)
    this.key.position.set(10, 18, 12)
    this.accent = new THREE.PointLight(0xe8b04b, 30, 60, 1.8)
    this.accent.position.set(-8, 6, -6)
    this.scene.add(this.ambient, this.key, this.accent)
  }

  /* ----------------------------- 模式切换 ----------------------------- */

  setMode(mode) {
    if (!SCULPT_MODES.includes(mode)) return
    this.mode = mode
    this.rebuild()
  }

  setPalette(id) {
    const p = PALETTES.find((x) => x.id === id)
    if (p) { this.palette = p; this.rebuild() }
  }

  regenerate() { this.rebuild() }

  _clearGroup() {
    if (!this.group) return
    // Reflector 自带离屏渲染目标, 需单独释放
    this.group.traverse((obj) => {
      if (obj.isReflector) obj.getRenderTarget()?.dispose()
    })
    this.scene.remove(this.group)
    disposeObject(this.group)
    this.group = null
    this.mesh = null
    this.dots = []
  }

  rebuild() {
    this._clearGroup()
    this.group = new THREE.Group()
    this.scene.background = new THREE.Color(this.palette.bg)
    this.scene.fog = new THREE.FogExp2(this.palette.bg, this.mode === 'room' ? 0.028 : 0.016)
    this.accent.color.set(this.palette.dots[0])

    if (this.mode === 'relief') this._buildRelief()
    else if (this.mode === 'sphere') this._buildSphere()
    else if (this.mode === 'cloud') this._buildCloud()
    else this._buildRoom()
    this.scene.add(this.group)
    this._t = 0
  }

  /* ------------------------------ builders ---------------------------- */

  _makeInstanced(count, material) {
    const geo = new THREE.SphereGeometry(1, 10, 8)
    const mesh = new THREE.InstancedMesh(geo, material, count)
    mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage)
    this.mesh = mesh
    this.group.add(mesh)
    return mesh
  }

  _applyColors(mesh) {
    const c = new THREE.Color()
    this.dots.forEach((d, i) => {
      c.set(d.colorIndex === 2 ? this.palette.hi : this.palette.dots[d.colorIndex])
      mesh.setColorAt(i, c)
    })
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true
  }

  /** 2.5D 浮雕: 密度场 (南瓜+月亮) → 波点网格, 深度即抬升 + 半径。 */
  _buildRelief() {
    const W = 22, D = 12, SP = 0.26
    for (let z = -D / 2; z <= D / 2; z += SP) {
      for (let x = -W / 2; x <= W / 2; x += SP) {
        const f = fieldAt((x + W / 2) / W, (z + D / 2) / D)
        if (!f.inside) continue
        this.dots.push({
          pos: new THREE.Vector3(x, f.depth * 2.8, z),
          r: 0.07 + f.depth * 0.16,
          phase: Math.random() * Math.PI * 2,
          colorIndex: f.depth > 0.72 ? 2 : (Math.random() < 0.5 ? 0 : 1),
        })
      }
    }
    const mesh = this._makeInstanced(this.dots.length,
      new THREE.MeshStandardMaterial({ roughness: 0.5, metalness: 0.05 }))
    this._applyColors(mesh)

    // 深色底板 + 射线拾取代理平面
    const ground = new THREE.Mesh(
      new THREE.PlaneGeometry(W + 6, D + 6),
      new THREE.MeshStandardMaterial({ color: this.palette.bg, roughness: 0.42, metalness: 0.3 }),
    )
    ground.rotation.x = -Math.PI / 2
    ground.position.y = -0.35
    this.group.add(ground)
    this.proxy = new THREE.Mesh(new THREE.PlaneGeometry(W, D))
    this.proxy.rotation.x = -Math.PI / 2
    this.proxy.visible = false
    this.group.add(this.proxy)
  }

  /** 表面波点: Fibonacci 球面叶序 (vogel 升维) + 草间双峰半径。 */
  _buildSphere() {
    const N = 2600, R = 5, GA = Math.PI * (3 - Math.sqrt(5))
    for (let i = 0; i < N; i++) {
      const y = 1 - (i / (N - 1)) * 2
      const rad = Math.sqrt(Math.max(0, 1 - y * y))
      const theta = GA * i
      const n = new THREE.Vector3(Math.cos(theta) * rad, y, Math.sin(theta) * rad)
      // 双峰: 35% 大点 / 65% 小点, 纬度带调制出节律
      const band = 0.5 + 0.5 * Math.sin(y * 9 + Math.sin(theta * 0.2) * 1.5)
      const big = Math.random() < 0.35
      const r = (big ? 0.16 : 0.06) * (0.8 + band * 0.45)
      this.dots.push({
        pos: n.clone().multiplyScalar(R + r * 0.55),
        normal: n,
        r,
        phase: Math.random() * Math.PI * 2,
        colorIndex: big ? 0 : (Math.random() < 0.12 ? 2 : 1),
      })
    }
    const mesh = this._makeInstanced(this.dots.length,
      new THREE.MeshStandardMaterial({ roughness: 0.45, metalness: 0.1 }))
    this._applyColors(mesh)
    // 暗色核心球 + 拾取代理
    const core = new THREE.Mesh(
      new THREE.SphereGeometry(R * 0.985, 48, 32),
      new THREE.MeshStandardMaterial({ color: this.palette.bg, roughness: 0.6 }),
    )
    this.group.add(core)
    this.proxy = new THREE.Mesh(new THREE.SphereGeometry(R, 16, 12))
    this.proxy.visible = false
    this.group.add(this.proxy)
  }

  /** 体波点云: 球体内均匀采样, "越靠心越大" + additive 混合。 */
  _buildCloud() {
    const N = 1700, R = 6.5
    for (let i = 0; i < N; i++) {
      // 均匀体采样: 随机方向 × cbrt(随机) 半径
      const u = Math.random() * 2 - 1
      const phi = Math.random() * Math.PI * 2
      const s = Math.sqrt(1 - u * u)
      const dir = new THREE.Vector3(s * Math.cos(phi), u, s * Math.sin(phi))
      const rad = R * Math.cbrt(Math.random())
      const depth = 1 - rad / R // 中心 = "近景"
      this.dots.push({
        pos: dir.multiplyScalar(rad),
        r: 0.035 + depth * 0.17,
        phase: Math.random() * Math.PI * 2,
        colorIndex: depth > 0.82 ? 2 : (Math.random() < 0.5 ? 0 : 1),
      })
    }
    const mesh = this._makeInstanced(this.dots.length, new THREE.MeshBasicMaterial({
      transparent: true, opacity: 0.85,
      blending: THREE.AdditiveBlending, depthWrite: false,
    }))
    this._applyColors(mesh)
    this.proxy = null // 体模式用射线-点距离扰动, 无需拾取代理
  }

  /** 无限镜屋: 波点壁纸五面 + 镜面背墙 + 悬浮波点 (镜像倍增)。 */
  _buildRoom() {
    const W = 18, H = 11, Dp = 24
    const tex = makeDotTexture(this.palette)
    tex.repeat.set(3, 2)
    const wallMat = new THREE.MeshStandardMaterial({ map: tex, roughness: 0.92 })
    const mkWall = (w, h, pos, rotY, rotX = 0) => {
      const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), wallMat)
      m.position.set(...pos)
      m.rotation.set(rotX, rotY, 0)
      return m
    }
    this.group.add(
      mkWall(W, H, [0, H / 2, Dp / 2], Math.PI),                 // 前墙 (相机身后)
      mkWall(Dp, H, [-W / 2, H / 2, 0], Math.PI / 2),            // 左墙
      mkWall(Dp, H, [W / 2, H / 2, 0], -Math.PI / 2),            // 右墙
      mkWall(W, Dp, [0, 0, 0], 0, -Math.PI / 2),                 // 地板
      mkWall(W, Dp, [0, H, 0], 0, Math.PI / 2),                  // 天花板
    )

    // 镜面背墙 (Reflector): 悬浮波点与壁纸在镜中倍增 → 无限纵深
    const mirror = new Reflector(new THREE.PlaneGeometry(W, H), {
      clipBias: 0.003,
      textureWidth: 1024,
      textureHeight: 1024,
      color: 0xb8b8c0,
    })
    mirror.position.set(0, H / 2, -Dp / 2 + 0.05)
    this.group.add(mirror)

    // 悬浮波点 (相机与镜面之间)
    const N = 420
    for (let i = 0; i < N; i++) {
      const big = Math.random() < 0.3
      this.dots.push({
        pos: new THREE.Vector3(
          (Math.random() - 0.5) * (W - 3),
          0.6 + Math.random() * (H - 2),
          (Math.random() - 0.5) * (Dp - 6),
        ),
        r: big ? 0.32 : 0.12,
        phase: Math.random() * Math.PI * 2,
        colorIndex: big ? 0 : (Math.random() < 0.15 ? 2 : 1),
      })
    }
    const mesh = this._makeInstanced(this.dots.length, new THREE.MeshStandardMaterial({
      roughness: 0.4, metalness: 0.05,
      emissive: new THREE.Color(this.palette.dots[0]), emissiveIntensity: 0.35,
    }))
    this._applyColors(mesh)
    this.proxy = null // 与 cloud 同: 射线-点距离扰动

    // 屋内点光 (草间展常用的暖色射灯感)
    const l1 = new THREE.PointLight(this.palette.dots[1], 40, 30, 1.8)
    l1.position.set(0, H - 1.5, 2)
    this.group.add(l1)
  }

  /* ------------------------------ 每帧更新 ---------------------------- */

  update(dt) {
    this._t += dt
    const cfg = CAMERA[this.mode]
    if (!this.orbit.dragging) this.orbit.angle += dt * cfg.autoSpeed

    // 相机: 环绕 (room 在屋内小幅摆动, lift 控制视高)
    const d = cfg.dist
    const lift = this.orbit.lift * (this.mode === 'room' ? 1.2 : 7)
    this.camera.position.set(
      Math.sin(this.orbit.angle) * d,
      cfg.height + lift,
      Math.cos(this.orbit.angle) * d,
    )
    this.camera.lookAt(0, cfg.targetY, this.mode === 'room' ? -d * 0.55 : 0)

    // 指针射线
    let hit = null
    let ray = null
    if (this.pointer.active && this.mesh) {
      this._ray.setFromCamera(this.pointer.ndc, this.camera)
      if (this.proxy) {
        const hits = this._ray.intersectObject(this.proxy, false)
        if (hits.length) hit = hits[0].point
      } else {
        ray = this._ray.ray
      }
    }

    // 波点实例矩阵: 呼吸 + 指针扰动
    const dots = this.dots
    for (let i = 0; i < dots.length; i++) {
      const p = dots[i]
      const breath = 1 + Math.sin(this._t * 1.5 + p.phase) * 0.09
      let ox = 0, oy = 0, oz = 0, boost = 0
      if (hit) {
        // 拾取点斥力 (relief/sphere)
        this._tmp.subVectors(p.pos, hit)
        const dist = this._tmp.length()
        if (dist < 2.4 && dist > 1e-4) {
          const push = (2.4 - dist) / 2.4
          this._tmp.multiplyScalar(push * 0.7 / dist)
          ox = this._tmp.x; oy = this._tmp.y; oz = this._tmp.z
          boost = push * 0.8
        }
      } else if (ray) {
        // 射线-点距离斥力 (cloud/room)
        ray.closestPointToPoint(p.pos, this._closest)
        this._tmp.subVectors(p.pos, this._closest)
        const dist = this._tmp.length()
        if (dist < 1.6 && dist > 1e-4) {
          const push = (1.6 - dist) / 1.6
          this._tmp.multiplyScalar(push * 0.8 / dist)
          ox = this._tmp.x; oy = this._tmp.y; oz = this._tmp.z
          boost = push * 0.9
        }
      }
      this._v.set(p.pos.x + ox, p.pos.y + oy + Math.sin(this._t * 0.7 + p.phase) * 0.05, p.pos.z + oz)
      const s = p.r * breath * (1 + boost)
      this._s.set(s, s, s)
      this._m.compose(this._v, this._q, this._s)
      this.mesh.setMatrixAt(i, this._m)
    }
    if (this.mesh) this.mesh.instanceMatrix.needsUpdate = true

    // 模式级动效: sphere 整体自转 / cloud 缓慢翻涌
    if (this.mode === 'sphere') this.group.rotation.y += dt * 0.1
    if (this.mode === 'cloud') {
      this.group.rotation.y += dt * 0.05
      this.group.rotation.x = Math.sin(this._t * 0.1) * 0.12
    }
  }

  dispose() {
    this.container.removeEventListener('pointerdown', this._onDown)
    this.container.removeEventListener('pointermove', this._onMove)
    this.container.removeEventListener('pointerleave', this._onLeave)
    window.removeEventListener('pointerup', this._onUp)
    this._clearGroup()
    super.dispose()
  }
}
