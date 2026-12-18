import React from 'react'

import Settings from '../guWkKsQtBfBjttRYoh1Eav.screen'
import type { Navigate } from '../shared/pharmacy/nav'

type Props = Partial<typeof args> & { onNavigate?: Navigate }

export default function DataSync(props: Props) {
  return <Settings {...props} initialTab="sync" />
}

export const args = {
  state: 'default',
}
