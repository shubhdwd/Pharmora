import React from 'react'

import Inventory from '../mhcBsfWSw4sLSL9ptGtBrC.screen'
import type { Navigate } from '../shared/pharmacy/nav'

type Props = Partial<typeof args> & { onNavigate?: Navigate }

export default function Forecast(props: Props) {
  return <Inventory state={props.state} onNavigate={props.onNavigate} initialTab="forecast" initialHorizon={Number(props.horizon) === 30 ? 30 : 7} />
}

export const args = {
  state: 'default',
  horizon: 7,
}

export const argTypes = {
  state: { control: 'select', options: ['default', 'loading', 'error'] },
  horizon: { control: 'radio', options: [7, 30] },
}
