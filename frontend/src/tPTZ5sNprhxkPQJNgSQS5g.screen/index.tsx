import React from 'react'

import AreaMap from '../kerFEytQgPdLCNnZKN4YxS.screen'
import type { Navigate } from '../shared/pharmacy/nav'

type Props = Partial<typeof args> & { onNavigate?: Navigate }

export default function UnmetDemand(props: Props) {
  return <AreaMap {...props} initialTab="unmet" />
}

export const args = {
  state: 'default',
}
