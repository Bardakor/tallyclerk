import type { Step } from '@/report'

/** One step in plain words. Models name the thing they aim at, scripts only have a position. */
export function describe(step: Step): string {
  const target = step.element ? lowerFirst(step.element) : 'at the mark'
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

/** "Save button" becomes "save button", but a code such as "CF-2210" or "ETA" keeps its capitals. */
function lowerFirst(text: string): string {
  return /^[A-Z][a-z]/.test(text) ? text.charAt(0).toLowerCase() + text.slice(1) : text
}
