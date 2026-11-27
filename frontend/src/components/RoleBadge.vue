<script setup lang="ts">
import { type Role, roleLabels } from '../services/booking'

defineProps<{ role: Role }>()
</script>

<template>
  <text class="role-badge" :class="'role-badge--' + role">{{ roleLabels[role] }}</text>
</template>

<style scoped>
.role-badge {
  display: inline-block;
  padding: var(--space-1) var(--space-3);
  border-radius: var(--radius-control);
  font-size: var(--text-caption);
  font-weight: 650;
  line-height: var(--line-title);
}

.role-badge--owner {
  color: var(--color-surface);
  background-color: var(--color-brand);
}

.role-badge--staff {
  color: var(--color-brand);
  background-color: var(--color-selection);
}

.role-badge--customer {
  color: var(--color-action-pressed);
  background-color: var(--color-blush);
}
</style>
