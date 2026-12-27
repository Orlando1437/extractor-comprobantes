import { BanIcon, CircleCheckIcon, ShieldCheckIcon, TriangleAlertIcon } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import type { Estado } from '@/types'

const ESTILOS: Record<Estado, { icono: typeof BanIcon; clase: string }> = {
  VALIDADO: { icono: CircleCheckIcon, clase: 'bg-exito-fondo text-exito' },
  REVISAR: { icono: TriangleAlertIcon, clase: 'bg-aviso-fondo text-aviso' },
  APROBADO: { icono: ShieldCheckIcon, clase: 'bg-primary text-primary-foreground' },
  ANULADO: { icono: BanIcon, clase: 'bg-muted text-muted-foreground' },
}

export function EstadoBadge({ estado }: { estado: Estado }) {
  const { icono: Icono, clase } = ESTILOS[estado]
  return (
    <Badge variant="secondary" className={cn('h-6 gap-1', clase)}>
      <Icono aria-hidden="true" />
      {estado}
    </Badge>
  )
}
