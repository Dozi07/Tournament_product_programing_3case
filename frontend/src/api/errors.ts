import type { ApiErrorBody } from './contracts'

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code: string,
    readonly requestId?: string,
    readonly details: Record<string, unknown> = {},
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

const statusMessages: Record<number, string> = {
  404: 'Объект не найден или относится к другому запуску.',
  409: 'Данные изменились или операция конфликтует с текущим состоянием.',
  413: 'Файл превышает допустимый размер.',
  415: 'Формат файла не поддерживается.',
  422: 'Проверьте заполнение полей и формат данных.',
}

export async function toApiError(response: Response): Promise<ApiError> {
  let body: { error?: ApiErrorBody } | undefined
  try {
    body = await response.json() as { error?: ApiErrorBody }
  } catch {
    body = undefined
  }
  const error = body?.error
  return new ApiError(
    error?.message || statusMessages[response.status] || 'Сервис временно недоступен. Повторите попытку.',
    response.status,
    error?.code || `http_${response.status}`,
    error?.request_id,
    error?.details,
  )
}

export function readableError(error: unknown): ApiError {
  if (error instanceof ApiError) return error
  if (error instanceof Error) return new ApiError(error.message || 'Не удалось связаться с API.', 0, 'network_error')
  return new ApiError('Неизвестная ошибка.', 0, 'unknown_error')
}
