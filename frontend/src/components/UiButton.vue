<script setup lang="ts">
withDefaults(defineProps<{
  variant?: 'primary' | 'secondary' | 'gold'
  disabled?: boolean
  loading?: boolean
}>(), { variant: 'primary', disabled: false, loading: false })

const emit = defineEmits<{ (event: 'press'): void }>()
</script>

<template>
  <button
    class="v3-button"
    :class="['v3-button--' + variant, { 'v3-button--disabled': disabled || loading }]"
    :disabled="disabled || loading"
    :loading="loading"
    hover-class="v3-button--pressed"
    :hover-start-time="0"
    @tap="emit('press')"
  ><slot /></button>
</template>

<style scoped>
.v3-button {
  display: flex;
  align-items: center;
  justify-content: center;
  box-sizing: border-box;
  min-height: var(--touch-target);
  width: 100%;
  padding: var(--space-2) var(--space-3);
  margin: 0;
  border: 1px solid var(--color-action);
  border-radius: var(--radius-control);
  color: white;
  background: linear-gradient(110deg, var(--color-action), var(--color-action-pressed));
  font-size: var(--text-body);
  font-weight: 600;
  line-height: var(--line-title);
}
.v3-button::after { border: 0; }
.v3-button--secondary { color: var(--color-brand); background: var(--color-surface); border-color: var(--color-gold-line); }
.v3-button--gold {
  color: var(--color-text); background: var(--gold-gradient); border-color: var(--color-gold-line);
  box-shadow: 0 3px 9px #9467392b, inset 0 1px 0 #fff9;
}
.v3-button--pressed { background: var(--color-action-pressed); }
.v3-button--secondary.v3-button--pressed { color: var(--color-action-pressed); background: var(--color-selection); }
.v3-button--gold.v3-button--pressed { background: var(--color-selection); }
.v3-button--disabled { background: var(--color-disabled); color: var(--color-muted); border-color: var(--color-disabled); }
</style>
