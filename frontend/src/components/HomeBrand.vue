<script setup lang="ts">
import { brand } from '../services/catalog'
import { type HomeModule } from '../services/home-layout'
defineProps<{ module: HomeModule }>()
</script>

<template>
  <view class="home-brand">
    <image v-if="module.image" class="home-brand__art" :src="module.image" mode="aspectFill" />
    <view class="home-brand__copy">
      <image v-if="!module.image" class="home-brand__sprig" src="/static/v3/brand-sprig.png" mode="aspectFit" aria-hidden="true" />
      <text class="home-brand__name">{{ module.title || brand.name }}</text>
      <text class="home-brand__tagline">{{ module.subtitle || brand.tagline }}</text>
      <text class="home-brand__english">{{ brand.english }}</text>
    </view>
  </view>
</template>

<style scoped>
.home-brand {
  position: relative;
  width: min(100%, max(220px, 62%));
  margin: 0 auto;
  text-align: center;
}
.home-brand__art { position: absolute; top: 0; left: 0; width: 100%; height: 100%; opacity: .82; }
.home-brand__copy { position: relative; padding: 10px 8px 18px; }
.home-brand__sprig { display: block; width: 35px; height: 36px; margin: 0 auto var(--space-1); }
.home-brand__name {
  display: block; color: var(--color-brand); font-family: var(--font-brand); font-size: var(--text-brand-compact);
  letter-spacing: .1em; line-height: var(--line-title);
}
.home-brand__tagline { display: block; margin-top: var(--space-2); color: var(--color-muted); letter-spacing: .13em; }
.home-brand__english { display: block; margin-top: var(--space-2); color: var(--color-brand); font-family: Georgia, serif; font-size: 10px; letter-spacing: .17em; }
</style>
