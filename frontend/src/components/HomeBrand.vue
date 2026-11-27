<script setup lang="ts">
import { brand } from '../services/catalog'
import { type HomeModule } from '../services/home-layout'
defineProps<{ module: HomeModule }>()
</script>

<template>
  <view class="home-brand">
    <image class="home-brand__art" :src="module.image || brand.brandPanel" mode="aspectFill" />
    <view class="home-brand__copy">
      <text class="home-brand__name">{{ module.title || brand.name }}</text>
      <text class="home-brand__tagline">{{ module.subtitle || brand.tagline }}</text>
      <text class="home-brand__english">{{ brand.english }}</text>
    </view>
  </view>
</template>

<style scoped>
.home-brand {
  position: relative;
  overflow: hidden;
  border: 1px solid var(--color-gold-line);
  border-radius: 20px;
  width: min(100%, max(220px, 62%));
  margin: 0 auto;
  background: var(--color-glass);
  box-shadow: var(--glass-shadow);
  -webkit-backdrop-filter: blur(10px);
  backdrop-filter: blur(10px);
  text-align: center;
}
.home-brand__art { position: absolute; top: 0; left: 0; width: 100%; height: 100%; opacity: .82; }
.home-brand__copy { position: relative; padding: 38px 8px 18px; }
.home-brand__name {
  display: block; color: var(--color-brand); font-family: var(--font-brand); font-size: var(--text-brand-compact);
  letter-spacing: .1em; line-height: var(--line-title);
}
.home-brand__tagline { display: block; margin-top: var(--space-2); color: var(--color-muted); letter-spacing: .13em; }
.home-brand__english { display: block; margin-top: var(--space-2); color: var(--color-brand); font-family: Georgia, serif; font-size: 10px; letter-spacing: .17em; }
</style>
