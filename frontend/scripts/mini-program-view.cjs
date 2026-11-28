const assert = require('node:assert/strict')
const { readFileSync } = require('node:fs')
const { resolve } = require('node:path')
const { setTimeout: delay } = require('node:timers/promises')

const refMarker = Symbol('ref')
let hooks
const ref = value => ({ [refMarker]: true, value })

// Exercise the generated Vue setup and event bindings without a WeChat device runtime.
const bindings = {
  ref, shallowRef: ref,
  computed: get => ({ [refMarker]: true, get value() { return get() } }),
  unref: value => value?.[refMarker] ? value.value : value,
  defineComponent: value => value,
  _export_sfc: value => value,
  watch: (read, run) => hooks.watch.push({ read, run, value: read() }),
  onLoad: callback => { hooks.load = callback },
  onShow: callback => { hooks.show = callback },
  onPullDownRefresh: () => {},
  e: (...parts) => Object.assign({}, ...parts),
  f: (values, callback) => values.map(callback),
  p: props => props,
  t: value => String(value),
  o: callback => callback,
  sr: () => {},
}

function component(root, name, props = {}, onEvent = () => {}) {
  let definition
  const create = value => { definition = value }
  const oldWx = global.wx
  try {
    global.wx = { createPage: create, createComponent: create }
    const entry = require.resolve(resolve(root, name + '.js'))
    delete require.cache[entry]
    require(entry)
  } finally {
    global.wx = oldWx
  }
  assert(definition, 'No compiled mini program component at ' + name)
  const lifecycle = { watch: [] }
  hooks = lifecycle
  const render = definition.setup(props, { emit: onEvent, expose() {} })
  hooks = undefined
  const read = () => render(props, {})
  const markup = readFileSync(resolve(root, name + '.wxml'), 'utf8')

  function show() {
    lifecycle.show?.()
    for (const watch of lifecycle.watch) {
      const current = watch.read()
      if (current !== watch.value) {
        watch.run(current, watch.value)
        watch.value = current
      }
    }
  }

  function row(className, id) {
    const tag = markup.split(/(?=<)/).find(text => text.startsWith('<button ') &&
      text.includes("'" + className + "'"))
    assert(tag, 'Missing row markup ' + className)
    const [, listKey] = tag.match(/wx:for="\{\{(\w+)\}\}"/)
    const [, idKey] = tag.match(/wx:key="(\w+)"/)
    const [, onTap] = tag.match(/bindtap="\{\{\w+\.(\w+)\}\}"/)
    const selected = tag.match(/aria-pressed="\{\{\w+\.(\w+)\}\}"/)?.[1]
    const disabled = tag.match(/disabled="\{\{\w+\.(\w+)\}\}"/)?.[1]
    const item = read()[listKey].find(row => row[idKey] === id)
    return item && { selected: item[selected], disabled: item[disabled], tap: item[onTap] }
  }

  function button(label) {
    const values = read()
    for (const tag of markup.matchAll(/<(ui-button|button) ([^>]+)>([^<]*)<\/\1>/g)) {
      const [, , attributes, text] = tag
      const caption = text.replace(/\{\{(\w+)\}\}/g, (_, key) => values[key] ?? '')
      if (caption !== label) continue
      const event = attributes.match(/bind(?:press|tap)="\{\{(\w+)\}\}"/)?.[1]
      const properties = attributes.match(/u-p="\{\{(\w+)\}\}"/)?.[1]
      if (event && values[event]) return { press: values[event], props: values[properties] }
    }
  }

  return { read, row, button, load: lifecycle.load, show }
}

async function until(value, label) {
  for (let step = 0; step < 250; step++) {
    const result = value()
    if (result) return result
    await delay(20)
  }
  throw new Error('Timed out waiting for ' + label)
}

module.exports = { bindings, component, until }
