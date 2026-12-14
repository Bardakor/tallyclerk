import type { Step } from '@/report'

/** One step in plain words. Models name the thing they aim at, scripts only have a position. */
export function describe(step: Step): string {
  const target = step.element ? step.element.charAt(0).toLowerCase() + step.element.slice(1) : 'at the mark'
  switch (step.name) {
    case 'click':
      return step.element ? `Clicks ${target}` : 'Clicks at the mark'
    case 'write':
      return step.element ? `Types ${step.text} in ${target}` : `Types ${step.text} at the mark`
    case 'scroll':
      return `Scrolls ${step.text}`
    case 'go_back':
      return 'Goes back one page'
    case 'wait':
      return 'Waits a second'
    case 'answer':
      return `Says: ${step.text}`
  }
}
