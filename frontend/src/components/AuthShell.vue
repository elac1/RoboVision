<template>
  <div class="auth-page">
    <section class="auth-visual">
      <span class="visual-glow visual-glow-a" />
      <span class="visual-glow visual-glow-b" />
      <div class="auth-orbit" aria-hidden="true">
        <span class="orbit-ring ring-one" />
        <span class="orbit-ring ring-two" />
        <span class="orbit-ring ring-three" />
        <span class="orbit-core" />
        <span class="orbit-box box-one" />
        <span class="orbit-box box-two" />
        <span class="orbit-box box-three" />
      </div>

      <div class="auth-visual-inner">
        <router-link to="/dashboard" class="auth-brand">
          <span class="auth-brand-mark">
            <svg viewBox="0 0 48 48" aria-hidden="true">
              <circle
                cx="24"
                cy="24"
                r="19"
                fill="none"
                stroke="rgba(255,255,255,.25)"
                stroke-width="1.5"
              />
              <path
                d="M7 24c5.2-8 11.2-12 17-12s11.8 4 17 12c-5.2 8-11.2 12-17 12S12.2 32 7 24Z"
                fill="none"
                stroke="#fff"
                stroke-width="2.2"
                stroke-linejoin="round"
              />
              <circle cx="24" cy="24" r="6.2" fill="#22d3ee" />
              <circle cx="26" cy="22" r="1.8" fill="#0b1220" opacity=".65" />
            </svg>
          </span>
          <span class="auth-brand-copy">
            <strong>RoboVision</strong>
            <small>VISUAL PERCEPTION PLATFORM</small>
          </span>
        </router-link>

        <div class="auth-hero">
          <span class="auth-kicker">PERCEPTION · TRACKING · ROBOTICS</span>
          <h1>让机器人<br /><em>看懂世界</em></h1>
          <p>
            以 YOLO 目标检测与 ByteTrack 多目标跟踪为核心，
            把视觉算法的实验、评估与结果沉淀到一个清晰可追踪的工作台中。
          </p>
          <ul class="auth-feature-list">
            <li>
              <span><el-icon><Aim /></el-icon></span>
              <div>
                <strong>目标检测</strong>
                <small>识别类别、置信度与检测框</small>
              </div>
            </li>
            <li>
              <span><el-icon><VideoCamera /></el-icon></span>
              <div>
                <strong>多目标跟踪</strong>
                <small>跨帧关联目标并分配 Track ID</small>
              </div>
            </li>
            <li>
              <span><el-icon><DataAnalysis /></el-icon></span>
              <div>
                <strong>实验分析</strong>
                <small>记录每次实验，比较结果与性能</small>
              </div>
            </li>
          </ul>
        </div>

        <div class="auth-stats">
          <div>
            <strong>2</strong>
            <span>算法组合</span>
          </div>
          <div>
            <strong>1</strong>
            <span>完整实验流程</span>
          </div>
          <div>
            <strong>V1.0</strong>
            <span>视觉实验平台</span>
          </div>
        </div>
      </div>
    </section>

    <section class="auth-form-side">
      <router-link to="/login" class="auth-mobile-brand">
        <span class="auth-brand-mark">
          <svg viewBox="0 0 48 48" aria-hidden="true">
            <path
              d="M7 24c5.2-8 11.2-12 17-12s11.8 4 17 12c-5.2 8-11.2 12-17 12S12.2 32 7 24Z"
              fill="none"
              stroke="#fff"
              stroke-width="2.2"
              stroke-linejoin="round"
            />
            <circle cx="24" cy="24" r="6.2" fill="#22d3ee" />
          </svg>
        </span>
        <span>
          <strong>RoboVision</strong>
          <small>视觉感知实验平台</small>
        </span>
      </router-link>
      <div class="auth-form-wrap">
        <slot />
      </div>
      <p class="auth-copyright">
        RoboVision V1.0 · 面向机器人应用的视觉感知与目标跟踪系统
      </p>
    </section>
  </div>
</template>

<style scoped>
.auth-page {
  display: grid;
  grid-template-columns: minmax(0, 1.08fr) minmax(0, 0.92fr);
  min-height: 100vh;
  background: #fff;
}

.auth-visual {
  position: relative;
  padding: 42px clamp(32px, 5vw, 72px);
  overflow: hidden;
  color: #fff;
  background:
    radial-gradient(circle at 16% 0%, rgba(14, 165, 233, 0.2), transparent 36%),
    radial-gradient(circle at 85% 80%, rgba(99, 102, 241, 0.16), transparent 38%),
    linear-gradient(145deg, #07101f 0%, #0b1b33 56%, #0c2440 100%);
}

.auth-visual::before {
  position: absolute;
  inset: 0;
  content: '';
  pointer-events: none;
  background-image: radial-gradient(
    rgba(255, 255, 255, 0.09) 1px,
    transparent 1px
  );
  background-size: 30px 30px;
  mask-image: linear-gradient(to bottom, rgba(0, 0, 0, 0.6), transparent 82%);
}

.auth-visual::after {
  position: absolute;
  bottom: 0;
  left: 0;
  width: 100%;
  height: 38%;
  pointer-events: none;
  content: '';
  background: linear-gradient(to top, rgba(6, 16, 31, 0.85), transparent);
}

.visual-glow {
  position: absolute;
  pointer-events: none;
  border-radius: 50%;
  filter: blur(10px);
}

.visual-glow-a {
  top: 16%;
  right: -14%;
  width: 420px;
  height: 420px;
  background: radial-gradient(circle, rgba(34, 211, 238, 0.13), transparent 68%);
}

.visual-glow-b {
  bottom: 4%;
  left: -12%;
  width: 340px;
  height: 340px;
  background: radial-gradient(circle, rgba(99, 102, 241, 0.14), transparent 68%);
}

.auth-visual-inner {
  position: relative;
  z-index: 2;
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: calc(100vh - 84px);
}

.auth-brand {
  display: inline-flex;
  gap: 12px;
  align-items: center;
  align-self: flex-start;
}

.auth-brand-mark {
  display: grid;
  flex: 0 0 42px;
  width: 42px;
  height: 42px;
  place-items: center;
  background: linear-gradient(135deg, #0ea5e9, #6366f1);
  border-radius: 13px;
  box-shadow: 0 10px 24px rgba(14, 165, 233, 0.28);
}

.auth-brand-mark svg {
  width: 34px;
  height: 34px;
}

.auth-brand-copy {
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.auth-brand-copy strong {
  font-size: 17px;
  color: #fff;
  letter-spacing: 0.01em;
}

.auth-brand-copy small {
  font-size: 8.5px;
  color: #94a3b8;
  letter-spacing: 0.16em;
}

.auth-hero {
  flex: 1;
  max-width: 560px;
  padding: 42px 0 28px;
  margin: auto 0;
}

.auth-kicker {
  font-size: 10px;
  font-weight: 700;
  color: #7dd3fc;
  letter-spacing: 0.2em;
}

.auth-hero h1 {
  margin: 16px 0 20px;
  font-size: clamp(42px, 5vw, 66px);
  font-weight: 700;
  line-height: 1.08;
  letter-spacing: -0.045em;
}

.auth-hero h1 em {
  font-style: normal;
  color: transparent;
  background: linear-gradient(110deg, #7dd3fc 8%, #a5b4fc 62%, #e0f2fe);
  -webkit-background-clip: text;
  background-clip: text;
}

.auth-hero p {
  max-width: 500px;
  margin: 0 0 28px;
  font-size: 14px;
  line-height: 1.85;
  color: #9fb0c8;
}

.auth-feature-list {
  display: grid;
  gap: 12px;
  padding: 0;
  margin: 0;
  list-style: none;
}

.auth-feature-list li {
  display: flex;
  gap: 11px;
  align-items: center;
}

.auth-feature-list li > span {
  display: grid;
  flex: 0 0 34px;
  width: 34px;
  height: 34px;
  color: #7dd3fc;
  place-items: center;
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid rgba(255, 255, 255, 0.09);
  border-radius: 10px;
}

.auth-feature-list div {
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.auth-feature-list strong {
  font-size: 13px;
  color: #e2e8f0;
}

.auth-feature-list small {
  font-size: 11px;
  color: #7c8da6;
}

.auth-stats {
  display: flex;
  gap: clamp(24px, 4vw, 52px);
  padding-top: 22px;
  border-top: 1px solid rgba(255, 255, 255, 0.09);
}

.auth-stats div {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.auth-stats strong {
  font-size: 22px;
  font-weight: 700;
  color: #fff;
  letter-spacing: -0.03em;
}

.auth-stats span {
  font-size: 11px;
  color: #7c8da6;
}

.auth-orbit {
  position: absolute;
  top: 6%;
  right: -12%;
  width: 460px;
  height: 460px;
  opacity: 0.55;
  pointer-events: none;
}

.orbit-ring {
  position: absolute;
  top: 50%;
  left: 50%;
  border: 1px solid rgba(125, 211, 252, 0.22);
  border-radius: 50%;
  transform: translate(-50%, -50%);
}

.ring-one {
  width: 100%;
  height: 100%;
}

.ring-two {
  width: 68%;
  height: 68%;
  border-style: dashed;
}

.ring-three {
  width: 34%;
  height: 34%;
  border-color: rgba(165, 180, 252, 0.3);
}

.orbit-core {
  position: absolute;
  top: 50%;
  left: 50%;
  width: 10px;
  height: 10px;
  background: #22d3ee;
  border-radius: 50%;
  box-shadow: 0 0 0 8px rgba(34, 211, 238, 0.12);
  transform: translate(-50%, -50%);
}

.orbit-box {
  position: absolute;
  width: 30px;
  height: 30px;
  border: 1px solid rgba(125, 211, 252, 0.65);
  border-radius: 4px;
}

.box-one {
  top: 33%;
  left: 32%;
  background: rgba(34, 211, 238, 0.08);
}

.box-two {
  top: 59%;
  left: 61%;
  width: 22px;
  height: 22px;
  border-color: rgba(165, 180, 252, 0.65);
  background: rgba(99, 102, 241, 0.1);
}

.box-three {
  top: 22%;
  left: 67%;
  width: 18px;
  height: 18px;
  border-color: rgba(52, 211, 153, 0.55);
}

.auth-form-side {
  display: flex;
  flex-direction: column;
  padding: 36px clamp(24px, 5vw, 68px);
  background: #fff;
}

.auth-mobile-brand {
  display: none;
  gap: 10px;
  align-items: center;
  align-self: flex-start;
}

.auth-mobile-brand .auth-brand-mark {
  flex-basis: 38px;
  width: 38px;
  height: 38px;
  border-radius: 11px;
}

.auth-mobile-brand .auth-brand-mark svg {
  width: 30px;
  height: 30px;
}

.auth-mobile-brand > span:last-child {
  display: flex;
  flex-direction: column;
}

.auth-mobile-brand strong {
  font-size: 16px;
}

.auth-mobile-brand small {
  font-size: 10px;
  color: var(--muted);
}

.auth-form-wrap {
  width: 100%;
  max-width: 420px;
  margin: auto;
}

.auth-copyright {
  margin: 26px 0 0;
  font-size: 11px;
  color: var(--muted-light);
  text-align: center;
}

@media (max-width: 1020px) {
  .auth-page {
    grid-template-columns: 1fr;
  }

  .auth-visual {
    display: none;
  }

  .auth-mobile-brand {
    display: flex;
  }
}

@media (max-width: 520px) {
  .auth-form-side {
    padding: 26px 20px;
  }
}
</style>

