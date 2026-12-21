import en from './strings/en.js'
import hi from './strings/hi.js'
const tables = {en, hi}
let current = 'en'
export const lang = () => current
export function setLang(code) { current = tables[code] ? code : 'en'; document.documentElement.lang = current }
export function t(key, vars = {}) {
  const text = tables[current][key] ?? en[key] ?? key
  return text.replace(/\{(\w+)\}/g, (_, k) => String(vars[k] ?? ''))
}
export function tn(key, n, vars = {}) { return t(`${key}.${n === 1 ? 'one' : 'other'}`, {n, ...vars}) }
export const locale = () => (current === 'hi' ? 'hi-IN' : 'en-GB')
