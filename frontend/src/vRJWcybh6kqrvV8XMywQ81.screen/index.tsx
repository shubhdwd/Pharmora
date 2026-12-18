import React from 'react'

import Inventory from '../mhcBsfWSw4sLSL9ptGtBrC.screen'
import type { Navigate } from '../shared/pharmacy/nav'

type Props = Partial<typeof args> & { onNavigate?: Navigate }

export default function Reorder(props: Props) {
  return <Inventory {...props} initialTab="reorder" />
}

export const args = {
  state: 'default',
}

export const argTypes = {
  state: { control: 'select', options: ['default', 'loading', 'error'] },
}
