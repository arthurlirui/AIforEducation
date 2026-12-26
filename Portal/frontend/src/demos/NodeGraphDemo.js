/**
 * NodeGraphDemo — AlgoHub 的缩影: Agent 经 Probe 观测宿主,
 * 动态接管未被界面覆盖的算法需求并沉淀为 Skill。
 * 节点浮动 + 边上脉冲流动; 点击画布触发一次"动态接管": 生成新 Skill 节点
 * 并向最近的节点连线, 稍后"沉淀"为常驻节点。
 */

import { i18n, t } from '../i18n.js'

const TYPES = {
  agent: { color: '#4fc3d9', r: 15, label: 'Agent' },
  probe: { color: '#7fd8e8', r: 9, label: 'Probe' },
  host: { color: '#8a97b8', r: 13, label: 'Host App' },
  skill: { color: '#e8b04b', r: 9, label: 'Skill' },
  plugin: { color: '#b58fd8', r: 9, label: 'Plugin' },
  code: { color: '#f28c6b', r: 8, label: 'Dynamic' },
}

export class NodeGraphDemo {
  constructor(canvas) {
    this.canvas = canvas
    this.ctx = canvas.getContext('2d')
    this._raf = null
    this._t = 0
    this._onClick = (e) => {
      const r = canvas.getBoundingClientRect()
      this.takeover(e.clientX - r.left, e.clientY - r.top)
    }
    canvas.addEventListener('pointerdown', this._onClick)
    this.resize()
    this._buildInitial()
  }

  resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2)
    const w = this.canvas.clientWidth || 600
    const h = this.canvas.clientHeight || 380
    this.canvas.width = w * dpr
    this.canvas.height = h * dpr
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
    this.w = w
    this.h = h
  }

  _mk(type, x, y, settle = true) {
    return {
      type, x, y, hx: x, hy: y,
      phase: Math.random() * Math.PI * 2,
      settle, born: this._t,
    }
  }

  _buildInitial() {
    const { w, h } = this
    this.nodes = []
    this.edges = []
    const agent = this._mk('agent', w * 0.5, h * 0.45)
    this.nodes.push(agent)
    const hosts = [
      this._mk('host', w * 0.14, h * 0.24),
      this._mk('host', w * 0.86, h * 0.28),
    ]
    const probes = [
      this._mk('probe', w * 0.3, h * 0.38),
      this._mk('probe', w * 0.7, h * 0.4),
    ]
    this.nodes.push(...hosts, ...probes)
    this._link(agent, probes[0]); this._link(agent, probes[1])
    this._link(probes[0], hosts[0]); this._link(probes[1], hosts[1])
    // 已沉淀的技能资产
    const skills = [
      this._mk('skill', w * 0.2, h * 0.74),
      this._mk('skill', w * 0.5, h * 0.82),
      this._mk('skill', w * 0.78, h * 0.72),
      this._mk('plugin', w * 0.36, h * 0.66),
      this._mk('code', w * 0.64, h * 0.7),
    ]
    this.nodes.push(...skills)
    this._link(agent, skills[0]); this._link(agent, skills[1]); this._link(agent, skills[2])
    this._link(skills[0], skills[3]); this._link(skills[1], skills[4])
  }

  _link(a, b) {
    this.edges.push({ a, b, pulse: Math.random(), speed: 0.4 + Math.random() * 0.5 })
  }

  takeover(x, y) {
    // 动态接管: 新 Skill 节点在点击处生成, 连向最近的 2 个节点
    const node = this._mk('skill', x, y, false)
    this.nodes.push(node)
    const near = this.nodes
      .filter((n) => n !== node)
      .sort((p, q) => Math.hypot(p.x - x, p.y - y) - Math.hypot(q.x - x, q.y - y))
      .slice(0, 2)
    for (const n of near) this._link(node, n)
    // 1.2s 后“沉淀”
    setTimeout(() => { node.settle = true }, 1200)
  }

  frame() {
    this._t += 0.016
    const { ctx, w, h } = this
    ctx.fillStyle = '#0a0e12'
    ctx.fillRect(0, 0, w, h)
    ctx.direction = i18n.lang === 'ar' ? 'rtl' : 'ltr'

    // 节点浮动
    for (const n of this.nodes) {
      const amp = n.settle ? 2.2 : 5
      n.x = n.hx + Math.sin(this._t * 0.7 + n.phase) * amp
      n.y = n.hy + Math.cos(this._t * 0.55 + n.phase * 1.3) * amp
    }

    // 边 + 脉冲
    for (const e of this.edges) {
      const { a, b } = e
      ctx.strokeStyle = 'rgba(79,195,217,0.22)'
      ctx.lineWidth = 1
      ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke()
      e.pulse = (e.pulse + 0.016 * e.speed) % 1
      const px = a.x + (b.x - a.x) * e.pulse
      const py = a.y + (b.y - a.y) * e.pulse
      ctx.fillStyle = '#7fd8e8'
      ctx.globalAlpha = 0.8
      ctx.beginPath(); ctx.arc(px, py, 2, 0, Math.PI * 2); ctx.fill()
      ctx.globalAlpha = 1
    }

    // 节点
    for (const n of this.nodes) {
      const type = TYPES[n.type]
      const birth = Math.min(1, this._t - n.born + 0.4)
      const r = type.r * (n.settle ? 1 : 0.7 + 0.3 * Math.abs(Math.sin(this._t * 6)))
      ctx.beginPath()
      ctx.arc(n.x, n.y, r, 0, Math.PI * 2)
      ctx.fillStyle = type.color
      ctx.globalAlpha = 0.28 * birth
      ctx.fill()
      ctx.globalAlpha = birth
      ctx.strokeStyle = type.color
      ctx.lineWidth = n.type === 'agent' ? 2.4 : 1.6
      ctx.stroke()
      // 中心点
      ctx.fillStyle = type.color
      ctx.beginPath(); ctx.arc(n.x, n.y, 2.4, 0, Math.PI * 2); ctx.fill()
      // 标签
      if (n.type === 'agent' || n.type === 'host') {
        ctx.fillStyle = 'rgba(236,233,226,0.75)'
        ctx.font = '11px "Segoe UI", sans-serif'
        ctx.textAlign = 'center'
        ctx.fillText(t(`demo.nodegraph.${n.type}`), n.x, n.y + type.r + 15)
      }
      ctx.globalAlpha = 1
    }

    ctx.fillStyle = 'rgba(160,157,168,0.7)'
    ctx.font = '11px "Cascadia Code", Consolas, monospace'
    ctx.textAlign = 'center'
    ctx.fillText(t('demo.nodegraph.hint'), w / 2, h - 12)
  }

  start() {
    this.frame() // 先画一帧 (隐藏页 rAF 节流时也保证有内容)
    if (this._raf !== null) return
    const loop = () => { this.frame(); this._raf = requestAnimationFrame(loop) }
    this._raf = requestAnimationFrame(loop)
  }

  stop() {
    if (this._raf !== null) { cancelAnimationFrame(this._raf); this._raf = null }
  }

  dispose() {
    this.stop()
    this.canvas.removeEventListener('pointerdown', this._onClick)
  }
}
