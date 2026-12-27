import { CircleAlertIcon } from 'lucide-react'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import type { ApiError } from '@/lib/api'

export function ErrorAviso({ error, alReintentar }: { error: ApiError; alReintentar?: () => void }) {
  return (
    <Alert variant="destructive">
      <CircleAlertIcon aria-hidden="true" />
      <AlertTitle>{error.titulo}</AlertTitle>
      <AlertDescription className="break-words">
        {error.detalle}
        {alReintentar && (
          <Button variant="outline" size="sm" className="mt-2 flex text-foreground" onClick={alReintentar}>
            Reintentar
          </Button>
        )}
      </AlertDescription>
    </Alert>
  )
}
