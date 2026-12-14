import { useRouteError } from 'react-router'
import { ButtonLink, Page } from '@/components/Page'

export function NotFound() {
  return (
    <Page title="There is nothing at this address" intro="The link may be old, or cut short.">
      <ButtonLink to="/">Go to the start</ButtonLink>
    </Page>
  )
}

export function Crashed() {
  console.error(useRouteError())
  return (
    <Page title="This page broke" intro="That is a fault in Tallyclerk. Nothing you did was lost.">
      <ButtonLink to="/" reloadDocument>
        Start again
      </ButtonLink>
    </Page>
  )
}
